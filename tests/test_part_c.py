"""Reproducibility, censoring, figures, report and entry-point regressions.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import ast
from PIL import Image
from pypdf import PdfReader
from docx import Document
from docx.oxml.ns import qn

from delivery.aggregation import confidence_interval, aggregate
from delivery.figures import make_figures
from delivery.grid import ROOT
from delivery.identity import STAMP
from delivery.oel_report import make_report
from delivery.scenarios import SEEDS, generate_scenario, scenario_problem
from delivery.study import run_study
from delivery.verification import exact_small_graph
from delivery.workflow import validate_artifacts


class StatisticsTests(unittest.TestCase):
    def test_known_student_t_interval(self):
        r=confidence_interval([1,2,3,4,5])
        self.assertEqual(r['n'],5)
        self.assertEqual(r['mean'],3)
        self.assertAlmostEqual(r['ci95'][0],1.0367568385,places=7)
        self.assertAlmostEqual(r['ci95'][1],4.9632431615,places=7)

    def test_empty_singleton_and_constant(self):
        self.assertIsNone(confidence_interval([])['mean'])
        self.assertIsNone(confidence_interval([5])['ci95'])
        self.assertEqual(confidence_interval([5,5,5])['ci95'],[5,5])

    def test_reject_nonfinite_and_missing_values(self):
        for values in ([None],[float('nan')],[float('inf')]):
            with self.assertRaises(ValueError):
                confidence_interval(values)

    def test_timeouts_not_imputed_as_zero(self):
        rows=[dict(label='ucs',status='success',cost=50,expanded=5,runtime=.1,peak_bytes=80),
              dict(label='ucs',status='time_limit',cost=None,expanded=10,runtime=.3,peak_bytes=100)]
        g=aggregate(rows)['groups']['ucs']
        self.assertEqual(g['successes'],1)
        self.assertEqual(g['successful']['cost']['mean'],50)
        self.assertIsNone(g['successful']['cost']['ci95'])
        self.assertEqual(g['all_attempts']['expanded']['mean'],7.5)
        self.assertEqual(g['statuses'],dict(success=1,time_limit=1))

    def test_all_censored_group_has_no_solution_mean(self):
        rows=[dict(label='ids',status='time_limit',cost=None,expanded=20,runtime=.3,peak_bytes=100)]
        g=aggregate(rows)['groups']['ids']
        self.assertEqual(g['successful']['cost']['n'],0)
        self.assertIsNone(g['successful']['cost']['mean'])


class ScenarioTests(unittest.TestCase):
    def test_fixed_cms_seed_sequence_and_reproducibility(self):
        self.assertEqual(SEEDS,tuple(range(1537985,1538009)))
        first=[generate_scenario(s,i) for i,s in enumerate(SEEDS)]
        second=[generate_scenario(s,i) for i,s in enumerate(SEEDS)]
        self.assertEqual(first,second)
        self.assertEqual(len({json.dumps(s['grid']) for s in first}),24)

    def test_generated_scenarios_keep_connected_rival_and_tolls(self):
        for i,seed in enumerate(SEEDS):
            spec=generate_scenario(seed,i)
            p=scenario_problem(spec)
            self.assertEqual(len(p.rules.tolls),2)
            self.assertIn(p.rules.initial_budget,(2,4,6))
            pending,seen=[p.city.start],{p.city.start}
            while pending:
                for q in p.city.neighbors(pending.pop()):
                    if q not in seen:
                        seen.add(q)
                        pending.append(q)
            self.assertIn(p.rules.rival_start,seen)
            self.assertTrue(set(p.city.stops)<=seen)

    def test_ablation_is_only_a_heuristic_change(self):
        from delivery.heuristics import make_heuristic
        p=scenario_problem(generate_scenario(SEEDS[0],0))
        graph,values=exact_small_graph(p)
        for kind in ('tour_only','no_recovery'):
            h=make_heuristic(p,kind)
            for s,edges in graph.items():
                self.assertLessEqual(h(s),values[s])
                for t,c in edges:
                    self.assertLessEqual(h(s),c+h(t))


class ArtifactTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.output=Path(cls.temp.name)
        with redirect_stdout(io.StringIO()):
            # Ten milliseconds was scheduler-sensitive during artifact setup;
            # correctness and document checks must not rely on such a tiny deadline.
            cls.data=run_study(cls.output,seconds=.1)
        cls.figures=make_figures(cls.data,cls.output)
        cls.report=make_report(cls.data,cls.output)
        from export_word import export_word
        cls.word,_,_=export_word(cls.output/'report/oel_report.md')

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_full_scenario_algorithm_coverage(self):
        self.assertEqual(len(self.data['rows']),240)
        manifest=json.loads((self.output/'scenario_manifest.json').read_text())
        self.assertEqual(len(manifest['scenarios']),24)
        self.assertEqual(hashlib.sha256((self.output/'scenario_manifest.json').read_bytes()).hexdigest(),
                         self.data['scenario_manifest_sha256'])

    def test_all_figures_generated_and_stamped(self):
        self.assertEqual(len(self.figures),16)
        for path in map(Path,self.figures):
            self.assertGreater(path.stat().st_size,3000)
            if path.suffix=='.png':
                with Image.open(path) as image:
                    self.assertEqual(image.info['Description'],STAMP)
                    self.assertGreater(min(image.size),500)
            else:
                self.assertIn(STAMP,PdfReader(path).pages[0].extract_text())

    def test_report_is_six_pages_with_title_identification_and_required_content(self):
        pages=PdfReader(self.output/'report/oel_report.pdf').pages
        self.assertEqual(len(pages),6)
        text='\n'.join(p.extract_text() for p in pages)
        self.assertIn(STAMP,pages[0].extract_text())
        self.assertEqual(self.report['report_tables_identified'],7)
        self.assertFalse(self.report['running_headers_footers_identification'])
        for required in ('PEAS','Admissibility proof','Consistency proof','26.67%',
                         '260','320','References','Confidence Intervals'):
            self.assertIn(required.casefold(),text.casefold())
        self.assertTrue(all(b['bottom_y']>=43 for b in self.report['column_bounds']))

    def test_artifact_validator_and_checksum_tampering(self):
        result=validate_artifacts(self.data,self.output,self.figures,self.report)
        self.assertEqual(result['search_runs'],240)
        damaged=dict(self.data,scenario_manifest_sha256='wrong')
        with self.assertRaises(AssertionError):
            validate_artifacts(damaged,self.output,self.figures,self.report)

    def test_csv_and_markdown_are_identified(self):
        for name in ('scenario_results.csv','part_c_summary.md','report/oel_report.md'):
            self.assertIn(STAMP,(self.output/name).read_text(encoding='utf-8'))

    def test_ablation_terms_and_all_transition_proof_cases(self):
        text=(self.output/'report/oel_report.md').read_text(encoding='utf-8').casefold()
        for required in ('removing terrain surcharge','removing depot-recovery term',
                         'theft leaves','depot recovery occurs','if theft follows',
                         'on terminal delivery','h(t)=0','tests check examples, not the theorem'):
            self.assertIn(required,text)
        self.assertNotIn('removing tour_only changes',text)
        self.assertNotIn('removing no_recovery changes',text)

    def test_supplementary_figure_is_explained(self):
        text=(self.output/'report/oel_report.md').read_text(encoding='utf-8')
        self.assertIn('supplementary route_comparison',text)
        self.assertEqual(text.count('!['),7)
        self.assertEqual(len(self.figures)//2,8)

    def test_pdf_reference_targets_are_complete_and_clickable(self):
        pages=PdfReader(self.output/'report/oel_report.pdf').pages
        targets=[]
        for page in pages:
            for reference in page.get('/Annots',[]):
                action=reference.get_object().get('/A')
                if action and '/URI' in action:
                    targets.append(str(action['/URI']))
        for url in ('https://doi.org/10.1109/TSSC.1968.300136',
                    'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.sem.html',
                    'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.t.html'):
            self.assertIn(url,targets)
        text=pages[-1].extract_text()
        self.assertNotIn('https://ai.stanford.edu/',text)
        self.assertNotIn('https://docs.scipy.org/doc/',text)

    def test_word_export_preserves_content_tables_figures_and_links(self):
        document=Document(self.word)
        self.assertEqual(len(document.tables),7)
        self.assertEqual(len(document.inline_shapes),7)
        self.assertEqual(document.styles['Normal'].font.size.pt,10)
        self.assertEqual(document.sections[-1]._sectPr.find(qn('w:cols')).get(qn('w:num')),'2')
        text='\n'.join(p.text for p in document.paragraphs)
        self.assertIn('Removing terrain surcharge',text)
        self.assertIn('Removing depot-recovery term',text)
        self.assertIn(STAMP,text)
        self.assertEqual(sum(p.text==STAMP for p in document.paragraphs),1)
        for table in document.tables:
            self.assertEqual(table.rows[-1].cells[0].text,STAMP)
        for section in document.sections:
            self.assertNotIn(STAMP,' '.join(p.text for p in section.footer.paragraphs))
            self.assertNotIn(STAMP,' '.join(p.text for p in section.header.paragraphs))
        targets=[r.target_ref for r in document.part.rels.values() if r.is_external]
        self.assertIn('https://doi.org/10.1109/TSSC.1968.300136',targets)


class EntryPointTests(unittest.TestCase):
    def test_oel_imports_have_no_semester_project_dependencies(self):
        forbidden={'semester_project','project','fleet','risk','dispatcher','minimax','pgmpy'}
        sources=[* (ROOT/'delivery').glob('*.py'),ROOT/'run_all.py',ROOT/'run_part_b.py',ROOT/'export_word.py']
        for source in sources:
            for node in ast.walk(ast.parse(source.read_text(encoding='utf-8'))):
                names=[a.name for a in node.names] if isinstance(node,ast.Import) else (
                    [node.module or ''] if isinstance(node,ast.ImportFrom) else [])
                self.assertFalse({name.split('.')[0] for name in names}&forbidden,source.name)
    def test_help_and_full_mode_options(self):
        import run_all
        output=io.StringIO()
        with redirect_stdout(output),self.assertRaises(SystemExit) as result:
            run_all.main(['--help'])
        self.assertEqual(result.exception.code,0)
        self.assertIn(STAMP,output.getvalue())
        self.assertIn('--full-experiments',output.getvalue())

    def test_tests_only_does_not_run_experiments(self):
        import run_all
        with tempfile.TemporaryDirectory() as folder,patch('run_all.run_tests',return_value=True),\
             patch('delivery.workflow.run_workflow') as workflow,redirect_stdout(io.StringIO()):
            self.assertEqual(run_all.main(['--tests-only','--output-dir',folder]),0)
            workflow.assert_not_called()

    def test_default_main_connects_part_a_to_part_c(self):
        import run_all
        with tempfile.TemporaryDirectory() as folder,patch('run_all.run_tests',return_value=True),\
             patch('delivery.workflow.run_workflow') as workflow,redirect_stdout(io.StringIO()):
            self.assertEqual(run_all.main(['--number','1','--repeats','1','--output-dir',folder]),0)
            workflow.assert_called_once_with(Path(folder),seconds=.3)
            self.assertTrue((Path(folder)/'part_a_results.json').exists())

    def test_render_only_avoids_benchmarks(self):
        import run_all
        with tempfile.TemporaryDirectory() as folder,patch('run_all.run_tests',return_value=True),\
             patch('delivery.workflow.run_workflow') as workflow,\
             patch('run_all.benchmark') as benchmark,redirect_stdout(io.StringIO()):
            self.assertEqual(run_all.main(['--render-only','--output-dir',folder]),0)
            workflow.assert_called_once_with(Path(folder),render_only=True)
            benchmark.assert_not_called()
