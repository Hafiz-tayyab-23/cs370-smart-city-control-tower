"""Six-page IEEE-style, two-column PDF and editable Markdown from actual evidence.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from pathlib import Path
import re
from xml.sax.saxutils import escape
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, Table, TableStyle, Image
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.units import mm
from pypdf import PdfReader
from PIL import Image as RasterImage
from .identity import STAMP, MEMBERS

WIDTH, HEIGHT = A4
MARGIN, GAP = 16*mm, 4.2*mm
COL = (WIDTH-2*MARGIN-GAP)/2


def compact_stat(group,key,scale=1):
    v=group['successful'][key]
    if v['mean'] is None:
        return 'N/A'
    if v['half_width'] is None:
        return f"{v['mean']/scale:.2f}; CI N/A"
    return f"{v['mean']/scale:.2f} +/- {v['half_width']/scale:.2f}"


def make_report(data,output_dir):
    output_dir=Path(output_dir)
    report_dir=output_dir/'report'
    report_dir.mkdir(parents=True,exist_ok=True)
    pdf_path=report_dir/'oel_report.pdf'
    styles={
        'p':ParagraphStyle('body',fontName='Times-Roman',fontSize=10,leading=12,spaceAfter=7,alignment=TA_JUSTIFY),
        'h':ParagraphStyle('heading',fontName='Times-Bold',fontSize=10,leading=12,spaceAfter=8),
        'section':ParagraphStyle('section',fontName='Times-Roman',fontSize=10,leading=12,spaceAfter=8,alignment=TA_CENTER),
        'subsection':ParagraphStyle('subsection',fontName='Times-Italic',fontSize=10,leading=12,spaceAfter=8),
        'caption':ParagraphStyle('caption',fontName='Times-Roman',fontSize=8,leading=9.5,spaceAfter=5),
        'ref':ParagraphStyle('reference',fontName='Times-Roman',fontSize=8,leading=10,spaceAfter=7,leftIndent=10,firstLineIndent=-10),
        'stamp':ParagraphStyle('stamp',fontName='Times-Roman',fontSize=5.8,leading=7,spaceAfter=5),
    }
    c=canvas.Canvas(str(pdf_path),pagesize=A4,pageCompression=1)
    c.setTitle('CS-370 OEL: Autonomous Delivery Agent - Modelling, Search and Experiments')
    c.setAuthor(STAMP)
    c.setSubject(STAMP)
    markdown=[f'# Autonomous Delivery Agent: Modelling, Search and Experiments\n\n{STAMP}\n']
    bounds=[]

    def new_page(number,title):
        if number>1:
            c.showPage()
        c.setFillColor(colors.black)
        if number==1:
            c.setFont('Times-Roman',24)
            c.drawCentredString(WIDTH/2,HEIGHT-28,'Autonomous Delivery Agent')
            c.setFont('Times-Roman',20)
            c.drawCentredString(WIDTH/2,HEIGHT-47,'Modelling, Search and Experiments')
            c.setFont('Times-Roman',7.2)
            c.drawCentredString(WIDTH/2,HEIGHT-62,STAMP)
            c.setFont('Times-Roman',8)
            c.drawCentredString(WIDTH/2,HEIGHT-75,'CS-370 Artificial Intelligence | OEL | Instance 230e1f32')
        else:
            c.setFont('Times-Bold',13)
            c.drawCentredString(WIDTH/2,HEIGHT-33,title)
            c.setFont('Times-Roman',8)
            c.drawCentredString(WIDTH/2,HEIGHT-47,'CS-370 Artificial Intelligence | OEL | Instance 230e1f32')
        c.setStrokeColor(colors.HexColor('#9cb0b9'))
        line_y=HEIGHT-(82 if number==1 else 55)
        c.line(MARGIN,line_y,WIDTH-MARGIN,line_y)
        c.setFillColor(colors.black)
        c.setFont('Times-Roman',8)
        c.drawCentredString(WIDTH/2,14,f'{number} / 6')

    def column(index,blocks):
        x=MARGIN+index*(COL+GAP)
        y=HEIGHT-(96 if c.getPageNumber()==1 else 69)
        for kind,value in blocks:
            if kind in {'p','h','caption'}:
                style=styles[kind]
                display=value
                if kind=='h' and (re.match(r'^[IVX]+\. ',value) or value=='References'):
                    style=styles['section']
                    display=value.upper()
                elif kind=='h' and re.match(r'^[A-C]\. ',value):
                    style=styles['subsection']
                para=Paragraph(escape(display),style)
                w,h=para.wrap(COL,HEIGHT)
                para.drawOn(c,x,y-h)
                y-=h+style.spaceAfter
                markdown.append(('\n## ' if kind=='h' else '\n')+value+'\n')
            elif kind=='image':
                name,height,caption=value
                with RasterImage.open(output_dir/'figures'/f'{name}.png') as artifact:
                    if artifact.info.get('Description')!=STAMP:
                        raise AssertionError(f'Figure lacks embedded identification: {name}')
                image=Image(str(output_dir/'figures'/f'{name}.png'),width=COL,height=height)
                image.drawOn(c,x,y-height)
                y-=height+4
                para=Paragraph(escape(caption),styles['caption'])
                _,h=para.wrap(COL,HEIGHT)
                para.drawOn(c,x,y-h)
                y-=h+4
                y-=7
                markdown.append(f'\n![{caption}](../figures/{name}.png)\n')
            elif kind=='table':
                heading,rows=value
                para=Paragraph(escape(heading),styles['caption'])
                _,h=para.wrap(COL,HEIGHT)
                para.drawOn(c,x,y-h)
                y-=h+4
                cells=[[Paragraph(escape(str(cell)),ParagraphStyle('cell',fontName='Times-Roman',fontSize=8,leading=9.5))
                        for cell in row] for row in rows]
                # One compact identification row belongs to the table itself.
                cells.append([Paragraph(escape(STAMP),styles['stamp'])]+['']*(len(rows[0])-1))
                table=Table(cells,colWidths=[COL/len(rows[0])]*len(rows[0]))
                table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dfebf0')),
                    ('VALIGN',(0,0),(-1,-1),'TOP'),('LINEBELOW',(0,0),(-1,0),.5,colors.grey),
                    ('LINEBELOW',(0,-1),(-1,-1),.4,colors.grey),
                    ('SPAN',(0,-1),(-1,-1)),
                    ('LEFTPADDING',(0,0),(-1,-1),3),('RIGHTPADDING',(0,0),(-1,-1),3),
                    ('TOPPADDING',(0,0),(-1,-1),4),('BOTTOMPADDING',(0,0),(-1,-1),4)]))
                _,h=table.wrap(COL,HEIGHT)
                table.drawOn(c,x,y-h)
                y-=h+5
                y-=7
                markdown.append('\n'+heading+'\n\n')
                markdown.append('| '+' | '.join(map(str,rows[0]))+' |\n'+
                    '| '+' | '.join(['---']*len(rows[0]))+' |\n'+
                    '\n'.join('| '+' | '.join(map(str,row))+' |' for row in rows[1:])+'\n'+
                    '| '+STAMP.replace('|',r'\|')+' |'+' |'*(len(rows[0])-1)+'\n')
            elif kind=='ref':
                text,links=value
                markup=escape(text)
                if links:
                    markup+='<br/>'+'; '.join(f'<a href="{escape(url)}" color="black">{escape(label)}</a>'
                                             for label,url in links)
                para=Paragraph(markup,styles['ref'])
                _,h=para.wrap(COL,HEIGHT)
                para.drawOn(c,x,y-h)
                y-=h+styles['ref'].spaceAfter
                markdown.append('\n'+text+' '+
                                '; '.join(f'[{label}]({url})' for label,url in links)+'\n')
            if y<43:
                raise ValueError(f'Report column overflow: page {c.getPageNumber()}, column {index}, y={y:.1f}')
        bounds.append(dict(page=c.getPageNumber(),column=index,bottom_y=y))

    new_page(1,'Autonomous Delivery Agent: Modelling, Search and Experiments')
    column(0,[('h','Abstract'),('p',
        'We model a terrain-weighted delivery city with a finite toll budget and a moving parcel-stealing rival. '
        'Six search algorithms were written from scratch over the complete delivery state. A recovery-and-terrain '
        'lower bound guides A* to a replay-verified optimal route of cost 260 on the assigned 23x23 instance; '
        'Greedy returns cost 320. Other assigned searches are censored by explicit time or memory limits. '
        'A separate 24-scenario seeded study reports outcome counts, success-conditioned means and 95% confidence '
        'intervals. The report includes component ablation, consistency evidence, an inadmissible counterexample '
        'and an IDS/A* memory comparison. No semester-project techniques are implemented.'),
        ('p','Index Terms: autonomous agents, graph search, admissible heuristics, constrained planning.'),
        ('h','I. Problem and provenance'),('p',
        'The CS-370 OEL [1] requires problem modelling, six searches, a justified original heuristic and reproducible '
        'experiments. CMS IDs 501652, 534907 and 501426 reproduce instance 230e1f32. The grid is 23x23 with 97 '
        'blocked cells. Depot (5,17) serves stops (5,9), (2,0), (10,17), (18,5), (8,21). Coordinates are zero-based '
        '(row,column). Entering road, grass, mud and ford costs 3, 4, 8 and 9, respectively. Returning after the last '
        'delivery is not required. The instructor waived the third twist requirement.'),('p',
        'The saved grid and PDFs are preserved. An externally supplied replacement generator with project support '
        'was accepted by the user; both checksum versions are retained. It reproduces the same OEL instance. '
        'We do not run project mode. Generated rival type blocker, depth 4 and slip probability 0.22 are retained; '
        'depth-based game search and stochastic slips belong to the later semester project.'),
        ('h','II. PEAS and agent choice'),('p',
        'Performance: deliver every parcel legally, then minimize summed terrain-entry costs. Environment: grid, '
        'depot, stops, toll gates, inventory, budget and moving rival. Actuators: legal north/east/south/west moves; '
        'delivery, reload and toll payment are automatic. Sensors: exact full simulator state, including rival '
        'position and parcel inventory. A model-based, cost-sensitive goal-based agent is appropriate.'),
        ('p','The NumPy loader validates terrain codes, coordinates and reachability. Vectorized lookup '
         '[infinity,3,4,8,9][grid+1] builds the cost map; a nested Python loop provides an exact-equality '
         'reference. Loading is excluded from the repeated timing benchmark. '+
         (f"On the recorded machine, median mapping times were "
          f"{data['part_a']['median_seconds_per_call']['numpy']*1e6:.2f} microseconds (NumPy) and "
          f"{data['part_a']['median_seconds_per_call']['python_loop']*1e6:.2f} microseconds (loop), "
          f"a {data['part_a']['loop_over_numpy_speedup']:.2f}x ratio." if 'part_a' in data else
          'Exact timing samples and machine details are retained in part_a_results.json.'))])
    column(1,[('image',('assigned_terrain',COL,'Fig. 1. Actual assigned terrain with depot, numbered stops, toll gates and rival start.')),
        ('h','III. Environment and explicit assumptions'),('p',
        'The OEL model is fully observable, deterministic, sequential, discrete and known. It is multi-agent and '
        'dynamic between turns; computation pauses the simulator. Slip would make the later project stochastic. '
        'A local reflex cannot distinguish carried from stolen inventory at the same stop, or legal from '
        'unaffordable entry at the same toll gate.'),('p',
        'The following are group-defined assumptions, not generated parameters: gates (0,0), (0,1), (0,3) charge '
        '2 on every entry; initial budget is 12 and never refills. The rival starts at (22,18), greedily approaches '
        'the undelivered stop nearest the vehicle, and resolves ties by stop ID and north/east/south/west/stay. '
        'Vehicle and rival cannot occupy the same cell. The depot is safe.'),('p',
        'After a vehicle move, reload and eligible delivery occur first. If all parcels are delivered the episode '
        'ends. Otherwise the rival moves and, when adjacent, steals the lowest-index carried parcel. Stolen '
        'parcels cannot be delivered until a depot visit reloads them. Delivered parcels are safe. These rules '
        'change transitions and feasibility, rather than only the display.')])

    new_page(2,'State, Algorithms and Heuristic Justification')
    column(0,[('h','IV. Complete search formulation'),('p',
        'State s=(p,D,S,b,r) stores vehicle position p, delivered parcel IDs D, stolen IDs S, remaining toll '
        'budget b and rival position r. D and S are disjoint immutable sets; carried parcels are the complement. '
        'Initially p=(5,17), D=S=empty, b=12, r=(22,18). The goal contains all five delivered IDs. Each search '
        'edge is one complete vehicle-plus-rival turn. The edge cost is destination terrain cost; toll money '
        'is a separate feasibility resource. The start occupancy costs zero.'),('p',
        'A legal action selects an adjacent free cell, excludes the current rival cell, and requires enough '
        'budget for its gate. Search keys include every state field: position-only deduplication would merge '
        'different futures. Rival position is necessary because it changes blocked actions, motion and theft. '
        'No time/history field is needed for the fixed Markovian policy. Accumulated path cost is a node label.'),
        ('table',('TABLE I. Implemented search policies',[['Method','Ordering / key property'],
            ['BFS','FIFO; minimum steps, not weighted cost'],['UCS','Minimum accumulated g'],
            ['DLS','Depth-first; explicit cutoff'],['IDS','DLS at increasing limits'],
            ['Greedy','Minimum h; ignores accumulated cost'],['A*','Minimum g+h; cost reopening']])),
        ('p','All algorithms are from scratch. heapq provides only the priority queue. A serial tie counter '
         'avoids comparing states. Cost-based searches reopen improved states and discard stale entries. '
         'Immutable parent labels reconstruct the exact queued route. DLS/IDS use explicit stacks and '
         'path-local cycle checks. IDS counts repeated work across iterations.'),
        ('h','V. Baselines and custom bound'),('p',
        'Let m be the minimum finite entry cost and U the undelivered stop coordinates. The admissible baselines '
        'are the nearest and farthest remaining-stop Manhattan distances multiplied by m. The custom bound '
        'also represents the remaining multi-stop tour, mandatory depot recovery and destination surcharges. '
        'A* optimality follows the usual admissible-search argument [2], with full-state cost reopening.'),
        ('p',f"Verification covers {data['consistency']['transitions']:,} assigned reachable transitions: "
         'zero kernel mismatches and zero consistency violations for the custom bound and both baselines. '
         'Independent graph enumeration and Bellman relaxation agree with UCS/A* on five solvable fixtures. '
         'Three connected-rival 3x3 fixtures are infeasible; their complete 142-state graphs include '
         '22 depot-recovery edges each. Finite tests support, but do not prove, the theorem.')])
    column(1,[('p',
        'Let R=U plus the depot if any parcel is stolen; otherwise R=U. Let L(p,R) be the shortest open '
        'Manhattan tour starting at p and visiting R. Define h(s)=m L(p,R)+sum over u in U of (c(u)-m), '
        'and h(goal)=0. This recovery-and-terrain combination is the group proposal; it is not a claim of '
        'research-level novelty. Obstacles, rival interference, future theft and budget restrictions are '
        'relaxed only inside h. Actual transitions enforce every rule.'),('h','A. Admissibility proof'),('p',
        'Every successful continuation visits every undelivered stop and, if inventory is stolen, the depot. '
        'Its step count is at least L because Manhattan distances lower-bound physical segment lengths. Each '
        'step costs at least m>0; each distinct delivery entry adds c(u)-m above that minimum. Stops '
        'are unique and distinct from the depot, so those delivery entries are distinct. Thus every '
        'solution costs at least h. These delivery entries are distinct, so surcharges are not double-counted. '
        'Infeasible states have infinite remaining cost. Permitting unrealistically convenient recovery '
        'order can only weaken the bound.'),('h','B. Consistency proof'),('p',
        'For a legal edge s to t entering adjacent q, the waypoint sets satisfy R(s) subset of '
        'R(t) union {q}. Prefix a minimum successor tour with the one-step move: it visits every '
        'old waypoint, so L(s)<=1+L(t). Rival blocking and toll affordability restrict which edges '
        'exist; they do not discount the terrain-entry cost c(q).'),('p',
        'Theft leaves the undelivered set unchanged and can only add the depot waypoint; no '
        'surcharge is removed. Depot recovery occurs only on entering q=depot, clears stolen '
        'inventory and removes only that visited waypoint, with no delivery surcharge change. '
        'In both cases h(s)-h(t)<=m<=c(q). Ordinary moves obey the same inequality.'),('p',
        'Delivery removes waypoint q and its surcharge c(q)-m, so h(s)-h(t)<=c(q). If theft '
        'follows that delivery, it may add a depot waypoint to R(t), which can only strengthen '
        'the successor bound; the inequality still holds. On terminal delivery, the last parcel '
        'must be carried, hence S(s) is empty and R(s)={q}. Then L(s)=1, h(s)=c(q), and '
        'h(t)=0; the rival turn is correctly skipped. Thus every legal edge satisfies '
        'h(s)<=c(s,t)+h(t). Tests check examples, not the theorem.'),
        ('h','C. Computation'),('p',
        'The exact relaxed tour is computed by a memoized subset recurrence: F(i,M)=min over j in M '
        'of d(i,j)+F(j,M without j), with F(i,empty)=0. At most (n+1)2^(n+1) suffix entries are needed. '
        'This replaces repeated permutations without changing heuristic values. Initial bounds are '
        '15 (nearest), 75 (farthest), 193 (custom), compared with optimal cost 260.')])

    new_page(3,'Verified Routes on the Assigned 23x23 Instance')
    column(0,[('image',('assigned_astar',COL,'Fig. 2. Custom A* route, independently replayed: cost 260, 59 moves.')),
        ('h','VI. Assigned-instance findings'),('p',
        'Custom A* returns cost 260 after 6,262 expansions. The admissible bound, finite positive-cost state '
        'model and correct reopening establish optimality. Agreement with assigned-instance UCS was not '
        'obtained: its resource-limited run is censored. This does not negate the A* proof or small-map '
        'oracle checks.'),('p',
        'The verified route serves all five stops and finishes with budget 12. It avoids toll cells and '
        'successful theft. Rival moves, occupancy constraints and theft opportunities were checked at '
        'every turn; an incident-free route does not mean those rules were disabled.'),
        ('image',('assigned_performance',COL*.50,'Fig. 4. Preserved 60-second experiment: observed work, with explicit censored outcomes.'))])
    column(1,[('image',('assigned_greedy',COL,'Fig. 3. Greedy route, independently replayed: cost 320, 65 moves.')),
        ('p','Greedy expands only 71 nodes but returns cost 320, a 23.08% gap relative to 260. Its '
         'low expansion count reflects its decision to ignore accumulated cost, not an optimality '
         'guarantee. Both routes are the actual saved paths, not illustrative sketches.'),
        ('table',('TABLE II. Assigned city, 60 s and 64 MiB; traced wall time',[['Method','Outcome','Cost','Expanded'],
            *[[{'bfs':'BFS','ucs':'UCS','dls':'DLS','ids':'IDS','greedy':'Greedy','astar':'A*'}[r['algorithm']],
               {'time_limit':'timeout','memory_limit':'memory','success':'solved'}[r['status']],
               '-' if r['cost'] is None else int(r['cost']),r['expanded']]
              for r in data['assigned_rows'] if r['seconds_limit']==60 and r['heuristic']=='custom']])),
        ('p','BFS, DLS and IDS timed out. UCS reached the memory cap; nearest- and farthest-baseline '
         'A* also reached it, after 255,426 and 235,213 expansions. Weighted A* timed out. These '
         'outcomes do not establish infeasibility. Full 10/30/60-second tables, memory values and '
         'separate untraced timings remain in the accompanying Part B report and JSON.'),
        ('p','Eight standalone plots are generated. The supplementary route_comparison plot puts '
         'Figures 2 and 3 side by side; it is omitted here to avoid duplicating maps within '
         'the six-page limit. The seven report figures cover all distinct views.')])

    new_page(4,'Experimental Design, Confidence Intervals and Censoring')
    column(0,[('h','VII. Reproducible study design'),('p',
        'We generated 24 smaller scenarios with seeds 1537985 through 1538008. Base seed is the sum '
        'of CMS IDs, 1,537,985; seed i is base+i. Each uses NumPy default_rng (PCG64). The manifest '
        'records every grid, cost, depot, stop, rival, gate, budget, family and rotation. The assigned '
        '23x23 city is never mixed into smaller-scenario averages.'),('p',
        'The final structured mix has six cases each: 4x4 clustered two-stop deliveries; rotated '
        '4x4 nearby two-stop deliveries; 3x3 two-stop connected-rival cases; and 4x4 short one-stop '
        'deliveries. Terrains, interior obstacles, toll locations, budgets and selected rotations '
        'are seeded. Border connectivity is preserved. Budgets are 2, 4 or 6; two gates cost 2 each. '
        'The unchanged full-state blocking, theft and depot-reload rules apply in every case.'),('p',
        'A pilot with widely separated destinations produced mostly infeasible tiny games. Pilot '
        'outputs are retained in outputs/pilot. Final templates cluster some stops to support '
        'meaningful successful comparisons while retaining an infeasible family. No individual '
        'seed is accepted or rejected by solver outcome; all final scenarios are reported. This '
        'is a structured benchmark distribution, not a representative sample of large cities.'),
        ('h','A. Limits and instrumentation'),('p',
        f"Each small run receives {data['limits']['seconds']:g} traced seconds, 16 MiB of traced Python allocations, "
        'and depth limit 24 for DLS/IDS. There are 240 runs: six core algorithms plus two admissible '
        'A* baselines and two ablation variants. A run can be successful, exhausted, timed out, '
        'memory-limited or depth-cutoff. Limits are soft and checked between search iterations. '
        'They measure Python allocations, not operating-system resident memory.'),('p',
        'Runtime and memory are distinguished: primary wall time includes tracemalloc overhead. '
        'A second untraced replay matches the same expansion workload; a censored replay stops '
        'at that count and is not a new memory-capped success. Correctness tests do not use '
        'performance thresholds. Timing and censoring can vary with hardware and load.'),
        ('image',('algorithm_performance',COL*.66,'Fig. 5. Smaller-scenario successful-run metrics; differing sample counts prevent naive rankings.'))])
    column(1,[('h','B. Statistical analysis'),('p',
        'For n observed successful solutions, each metric uses xbar +/- t(0.975,n-1)*s/sqrt(n), '
        'where s is the sample standard deviation (ddof=1) [3]. No CI is reported for n<2; empty '
        'groups have no mean. Cost is available only after a verified complete solution. Timeouts '
        'are never assigned zero cost. All-attempt observed expansions, runtime and memory also '
        'receive separate descriptive intervals in the JSON.'),('p',
        'Success-conditioned means are subject to selection bias: an algorithm solving only '
        'easier cases cannot be ranked fairly against one solving more cases by those means '
        'alone. Outcome counts and paired common-success ablations accompany the intervals. '
        'CIs quantify variation within this fixed scenario mixture; independence, normal-mean '
        'approximation and heterogeneous strata limit broad inference. No confidence interval '
        'is inferred from the single assigned map.'),
        ('image',('algorithm_outcomes',COL*.58,'Fig. 6. Counts include every final seeded case; exhausted is distinct from timeout.')),
        ('h','C. Reproduction modes'),('p',
        'python run_all.py runs regressions, the Part A benchmark, the 24-scenario study, ablation, '
        'reference route replays, figures, report and artifact validation. Routine mode reuses '
        'verified assigned Part B measurements, with source checksum recorded. '
        'python run_all.py --full-experiments also reruns assigned 10/30/60-second searches and '
        'uses 2-second limits on the small scenarios. Full mode can take many minutes. '
        '--tests-only runs regressions; --render-only renders previously measured evidence.'),('p',
        'Outputs include scenario_manifest.json, scenario_results.csv, part_c_results.json, '
        'part_c_summary.md, eight figures in PNG/PDF, this PDF and editable Markdown. All '
        'figures, tables, logs and reports carry the full group identification stamp.')])

    groups=data['summary']['groups']
    labels=['bfs','ucs','dls','ids','greedy/custom','astar/custom']
    names=['BFS','UCS','DLS','IDS','Greedy','A* custom']
    new_page(5,'Smaller-Scenario Results and Heuristic Ablation')
    column(0,[('h','VIII. Success-conditioned results'),
        ('table',('TABLE III. Mean +/- 95% CI; n/N explicitly shown',[['Method','n/N','Cost','Expanded'],
         *[[name,f"{groups[k]['successes']}/{groups[k]['attempts']}",compact_stat(groups[k],'cost'),
            compact_stat(groups[k],'expanded')] for name,k in zip(names,labels)]])),
        ('table',('TABLE IV. Same successful subsets; traced runtime',[['Method','Time (ms)','Peak (KiB)'],
         *[[name,compact_stat(groups[k],'runtime',.001),compact_stat(groups[k],'peak_bytes',1024)]
           for name,k in zip(names,labels)]])),
        ('p','The accompanying outcome counts are essential. BFS/IDS target depth, so they need '
         'not minimize terrain cost. DLS may return a long first route or spend its entire budget '
         'on deep branches. UCS and admissible A* should agree on solved-state optima; every '
         'successful measured path is checked through the original step implementation.'),
        ('h','A. Ablation definition'),('p',
        'Full custom uses tour length, depot recovery and terrain surcharge. Removing terrain '
        'surcharge (code: tour_only) retains the depot-recovery term. Removing depot-recovery '
        'term (code: no_recovery) retains terrain surcharges. These are heuristic relaxations; neither '
        'changes actual theft, toll or recovery transitions. Each variant runs on all 24 cases.')])
    ablation_rows=[['Variant','n/N','Expanded','Cost']]
    for k,name in [('astar/nearest','Nearest'),('astar/farthest','Farthest'),('astar/tour_only','Terrain surcharge removed'),
                   ('astar/no_recovery','Depot-recovery term removed'),('astar/custom','Full custom')]:
        g=groups[k]
        ablation_rows.append([name,f"{g['successes']}/{g['attempts']}",compact_stat(g,'expanded'),compact_stat(g,'cost')])
    ablation_names={'tour_only':'removing terrain surcharge','no_recovery':'removing depot-recovery term'}
    pair_text=' '.join(f"{ablation_names[k].capitalize()} changes expansions by {v['expansion_difference_ci']['mean']:.2f} "
                      f"+/- {v['expansion_difference_ci']['half_width']:.2f} (95% CI) "
                      f"on {v['n']} common successes (reduced minus full)."
                      for k,v in data['paired_ablation'].items() if v['n'])
    column(1,[('table',('TABLE V. Admissible heuristic comparison and ablation',ablation_rows)),
        ('image',('heuristic_ablation',COL*.55,'Fig. 7. Component ablation and admissible baselines; whiskers are 95% t intervals.')),
        ('p',pair_text),('p',
        'The recovery term can have no measurable expansion effect on the successful short-leg '
        'subset if the decisive search states do not need recovery. Its paired interval spans '
        'zero; a clear effect is not established. This does not justify removing the theft rule. The '
        'surcharge effect depends on destination terrain and the remaining search frontier.')])

    new_page(6,'Counterexample, Memory Trade-offs and Conclusions')
    memory_rows=[['Method','Outcome','Expanded','Peak KiB']]
    for r in data['memory_experiment']:
        memory_rows.append([r['algorithm'].upper(),r['status'],r['expanded'],f"{r['peak_bytes']/1024:.1f}"])
    column(0,[('h','IX. Inadmissible heuristic counterexample'),('p',
        'Weighted A* uses ten times the farthest-stop Manhattan lower bound. On an explicit '
        'two-route fixture, UCS and custom A* obtain optimal cost 15, whereas weighted A* takes '
        'the shorter three-step mud route costing 19: (19-15)/15*100=26.67%. Reference replay '
        'checks both paths. The fixture rival occupies an explicitly isolated component; this '
        'is not a modified assigned-city experiment. Toll constraints remain active.'),
        ('table',('TABLE VI. Reproducible weighted counterexample',[['Solver','Cost','Expanded'],
            ['UCS','15','8'],['Custom A*','15','6'],['Weighted A*','19','3']])),
        ('p','The saved Part B 100-repeat untraced medians show weighted A* faster on this fixture. '
         'Fewer expansions and lower runtime do not imply better solution quality. On the full '
         'assigned instance, weighted A* did not finish within its budgets; no full-city gap '
         'is fabricated.'),('h','X. IDS versus A* under a memory cap'),
        ('table',('TABLE VII. Assigned map: 1 MiB cap, 10-second wall limit',memory_rows)),
        ('p','IDS stays near 136.5 KiB but times out after 36,059 cumulative expansions; it reaches '
         'depth 10 without a solution. Custom A* reaches the memory cap after 2,115 expansions '
         'before completing its route. This demonstrates a storage/time trade-off, not that '
         'IDS solves the assigned map. At 64 MiB, custom A* completes; even 60-second IDS '
         'reaches only depth 12, well short of the found 59-move route.')])
    column(1,[('h','XI. Limitations and viva discussion'),('p',
        'Terrain connectivity alone does not guarantee feasibility under a blocker, theft and '
        'budget. The deterministic one-step rival is a documented OEL surrogate, not the '
        'semester-project adversarial player. Toll placement, budget, theft order and safe '
        'depot behavior are simulation assumptions. Different assumptions can change feasibility.'),
        ('p','Small maps and short clustered stops favor quick solutions; their success rates '
         'do not generalize to 23x23 cities. Their fixed stratified seed mix is not a random '
         'sample of every possible delivery task. Time-limited measurements are censored, '
         'and DLS/IDS have explicit depth limits. Traced memory excludes resident interpreter '
         'memory. Instrumented times and untraced matched-work times answer different '
         'questions. Confidence intervals do not repair success-selection bias; linear t intervals '
         'can extend below zero for sparse or skewed positive metrics.'),
        ('h','XII. Conclusion and reproducibility'),('p',
        'The OEL foundation provides validated vectorized costs, complete twist-aware state '
        'transitions, six tested searches and a proved heuristic. Assigned custom A* cost '
        '260 is optimal under this model; Greedy cost 320 is legal but 23.08% worse. The '
        'small-scenario evidence and censored full-city results are reported separately. '
        'All generated routes are checked against public reference transitions. The '
        'remaining semester-project work is deliberately outside scope.'),('p',
        'For the viva, BFS explores by depth, UCS by terrain cost, and A* uses a lower bound '
        'to avoid irrelevant expansion while preserving optimality. Greedy sacrifices '
        'optimality for speed. IDS reduces retained frontier memory by repeating shallow '
        'searches. Members should be ready to explain each state field, rule, proof and '
        'limitation. Implementation and report preparation used AI assistance; no individual '
         'contribution claims are inferred.'),('h','References'),
        ('ref',('[1] CS-370 Artificial Intelligence, "Autonomous Delivery Agent: Modelling and Route '
                'Planning," Open Ended Lab assignment and supplied instance generator, course materials.',[])),
        ('ref',('[2] P. E. Hart, N. J. Nilsson, and B. Raphael, "A formal basis for the heuristic '
                'determination of minimum cost paths," IEEE Trans. Syst. Sci. Cybern., vol. 4, '
                'no. 2, pp. 100-107, Jul. 1968, doi: 10.1109/TSSC.1968.300136.',
                [('DOI: 10.1109/TSSC.1968.300136','https://doi.org/10.1109/TSSC.1968.300136')])),
        ('ref',('[3] SciPy Developers, "scipy.stats.sem" and "scipy.stats.t," SciPy API Reference. '
                'Accessed: Dec. 19, 2026. [Online]. Available:',
                [('scipy.stats.sem documentation','https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.sem.html'),
                 ('scipy.stats.t documentation','https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.t.html')]))])
    c.save()
    (output_dir/'report/oel_report.md').write_text('\n'.join(markdown),encoding='utf-8')
    validation=validate_report(pdf_path)
    validation['column_bounds']=bounds
    return validation


def validate_report(path):
    reader=PdfReader(path)
    if not 4<=len(reader.pages)<=6:
        raise AssertionError(f'Expected 4-6 report pages, got {len(reader.pages)}')
    combined=[]
    for index,page in enumerate(reader.pages):
        text=page.extract_text()
        combined.append(text)
        if index==0 and STAMP not in text:
            raise AssertionError('Identification missing below report title')
        def check_margins(fragment,cm,tm,font,size):
            y=cm[5]+tm[5]
            if (y<40 or (index>0 and y>HEIGHT-55)) and any(name in fragment for name,_ in MEMBERS):
                raise AssertionError('Repeated group identification in report header/footer')
        page.extract_text(visitor_text=check_margins)
        if len(text)<500:
            raise AssertionError(f'Suspiciously empty report page {index+1}')
    normalized=re.sub(r'\s+',' ',' '.join(combined))
    if normalized.count(STAMP)!=8:
        raise AssertionError('Expected only title identification plus seven table identification rows')
    return dict(group_stamp=STAMP,pages=len(reader.pages),title_identification_valid=True,
                report_tables_identified=7,duplicate_figure_name_blocks=False,
                running_headers_footers_identification=False,
                page_text_characters=[len(p.extract_text()) for p in reader.pages])
