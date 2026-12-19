"""Measured Part C workflow and artifact integrity checks.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
import hashlib
import json
from pathlib import Path
from PIL import Image
from pypdf import PdfReader
from .figures import make_figures
from .identity import STAMP
from .oel_report import make_report
from .study import run_study, write_tables


def validate_artifacts(data,output_dir,figure_paths,report_validation):
    output_dir=Path(output_dir)
    manifest=output_dir/'scenario_manifest.json'
    if hashlib.sha256(manifest.read_bytes()).hexdigest()!=data['scenario_manifest_sha256']:
        raise AssertionError('Scenario manifest checksum mismatch')
    specs=json.loads(manifest.read_text(encoding='utf-8'))['scenarios']
    if len(specs)<20 or len({s['seed'] for s in specs})!=len(specs):
        raise AssertionError('At least 20 distinct seeds are required')
    if len(data['rows'])!=len(specs)*10:
        raise AssertionError('Incomplete scenario/algorithm coverage')
    for spec in specs:
        rows=[r for r in data['rows'] if r['scenario_id']==spec['scenario_id']]
        if len({r['label'] for r in rows})!=10:
            raise AssertionError('Missing algorithm or heuristic run')
    for path in map(Path,figure_paths):
        if path.suffix=='.png':
            with Image.open(path) as image:
                if image.info.get('Description')!=STAMP or min(image.size)<500:
                    raise AssertionError(f'Invalid or unstamped figure: {path}')
                image.verify()
        elif STAMP not in PdfReader(path).pages[0].extract_text():
            raise AssertionError(f'Unstamped vector figure: {path}')
    return dict(group_stamp=STAMP,scenario_count=len(specs),search_runs=len(data['rows']),
                unique_seeds=True,manifest_checksum_valid=True,figure_count=len(figure_paths)//2,
                all_figures_stamped=True,report=report_validation)


def run_workflow(output_dir,seconds=.3,render_only=False):
    output_dir=Path(output_dir)
    data=(json.loads((output_dir/'part_c_results.json').read_text(encoding='utf-8')) if render_only
          else run_study(output_dir,seconds=seconds))
    if render_only:
        write_tables(data,output_dir)
    figures=make_figures(data,output_dir)
    report_validation=make_report(data,output_dir)
    from export_word import export_word
    word_path,tables,images=export_word(output_dir/'report/oel_report.md')
    validation=validate_artifacts(data,output_dir,figures,report_validation)
    validation['word_report']=dict(path=str(word_path),tables=tables,embedded_figures=images,
                                   identification_valid=True)
    (output_dir/'validation.json').write_text(json.dumps(validation,indent=2)+'\n',encoding='utf-8')
    print(f"Validated {validation['scenario_count']} scenarios, {validation['search_runs']} runs, "
          f"{validation['figure_count']} figures and {report_validation['pages']} report pages.",flush=True)
    return validation
