"""Publication figures from measured data; no fabricated route or missing cost.

Hafiz Muhammad Tayyab Zia (501652) | Mursaleen Ahmad (534907) | Eesha Siddiqui (501426)
"""
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np
from .grid import load_instance
from .model import DeliveryProblem
from .identity import STAMP

MAIN = ['bfs','ucs','dls','ids','greedy/custom','astar/custom']
NAMES = ['BFS','UCS','DLS','IDS','Greedy','A* custom']
COLORS = ['#627d98','#497c9b','#a17658','#b29461','#d35f75','#176b78']
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                     'axes.spines.right':False,'savefig.facecolor':'white'})


def save_figure(fig, folder, name):
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    fig.text(.5,.018,STAMP,ha='center',va='bottom',fontsize=7,color='#243746')
    paths = []
    for extension in ('png','pdf'):
        path = folder/f'{name}.{extension}'
        metadata = {'Description':STAMP} if extension=='png' else {'Subject':STAMP,'Author':STAMP}
        fig.savefig(path,dpi=220,metadata=metadata)
        paths.append(str(path))
    plt.close(fig)
    return paths


def draw_map(ax, problem, title, route=None, route_color='#176b78'):
    cmap = ListedColormap(['#263544','#e7ebed','#b8cbaa','#b99b78','#8bb8d1'])
    ax.imshow(problem.city.grid,cmap=cmap,norm=BoundaryNorm([-1.5,-.5,.5,1.5,2.5,3.5],5))
    if route:
        xy = np.asarray(route)
        ax.plot(xy[:,1],xy[:,0],color=route_color,lw=2.3,zorder=3,alpha=.9)
        for i in range(0,len(xy)-1,7):
            ax.annotate('',xy=(xy[i+1,1],xy[i+1,0]),xytext=(xy[i,1],xy[i,0]),
                        arrowprops=dict(arrowstyle='->',color=route_color,lw=1.8))
    r,c = problem.city.start
    ax.scatter(c,r,marker='*',s=190,color='#f3b63f',edgecolor='#263544',zorder=6)
    for i,(r,c) in enumerate(problem.city.stops):
        ax.scatter(c,r,s=75,color='white',edgecolor='#154c68',lw=1.6,zorder=5)
        ax.text(c+.45,r-.35,str(i+1),fontsize=10,weight='bold',color='#102d3e',
                bbox=dict(facecolor='white',edgecolor='none',alpha=.8,pad=.4),zorder=7)
    for (r,c),_ in problem.rules.tolls:
        ax.scatter(c,r,s=70,marker='s',facecolor='#f6cf71',edgecolor='#6d4c00',zorder=5)
    r,c = problem.rules.rival_start
    ax.scatter(c,r,s=85,marker='X',facecolor='#a8324b',edgecolor='white',zorder=5)
    ax.set(title=title,xlabel='Column',ylabel='Row',xticks=range(0,23,2),yticks=range(0,23,2))
    ax.set_xticks(np.arange(-.5,23,1),minor=True)
    ax.set_yticks(np.arange(-.5,23,1),minor=True)
    ax.grid(which='minor',color='white',lw=.2,alpha=.35)
    ax.tick_params(which='minor',length=0)


def map_legend(fig):
    items = [Patch(color=c,label=t) for c,t in zip(
        ['#263544','#e7ebed','#b8cbaa','#b99b78','#8bb8d1'],
        ['Blocked','Road (3)','Grass (4)','Mud (8)','Ford (9)'])]
    items += [Line2D([],[],marker=m,color='none',markerfacecolor=c,markeredgecolor='#263544',
                     markersize=8,label=l) for m,c,l in [('*','#f3b63f','Depot'),
                     ('o','white','Stops 1–5'),('s','#f6cf71','Toll (2)'),('X','#a8324b','Rival start')]]
    fig.legend(handles=items,loc='lower center',bbox_to_anchor=(.5,.055),ncol=5,fontsize=8,frameon=False)


def make_figures(data, output_dir):
    folder = Path(output_dir)/'figures'
    problem = DeliveryProblem(load_instance()[0])
    paths = []
    for algorithm,name,title,color in [(None,'assigned_terrain','Assigned city · 230e1f32','#176b78'),
            ('astar','assigned_astar','Custom A* · cost 260 · 59 moves','#176b78'),
            ('greedy','assigned_greedy','Greedy · cost 320 · 65 moves','#c24d72')]:
        fig,ax=plt.subplots(figsize=(8,8))
        draw_map(ax,problem,title,data['assigned_routes'][algorithm]['route'] if algorithm else None,color)
        fig.subplots_adjust(bottom=.20,top=.93,left=.10,right=.94)
        map_legend(fig)
        paths += save_figure(fig,folder,name)
    fig,axes = plt.subplots(1,2,figsize=(12,7.2))
    for ax,a,color in zip(axes,['astar','greedy'],['#176b78','#c24d72']):
        r = data['assigned_routes'][a]
        draw_map(ax,problem,f"{a.upper()} · {r['cost']:g} cost · {r['steps']} moves",r['route'],color)
    fig.suptitle('Verified routes on the same 23 × 23 city',fontsize=16,weight='bold',y=.97)
    fig.subplots_adjust(bottom=.23,top=.89,wspace=.18)
    map_legend(fig)
    paths += save_figure(fig,folder,'route_comparison')

    groups = data['summary']['groups']
    fig,axes=plt.subplots(2,2,figsize=(11,8))
    for ax,key,title,scale in zip(axes.flat,['cost','expanded','runtime','peak_bytes'],
            ['Solution terrain cost','Nodes expanded','Traced runtime (ms)','Peak Python allocations (KiB)'],[1,1,.001,1024]):
        vals = [groups[k]['successful'][key] for k in MAIN]
        ax.bar(range(6),[v['mean']/scale if v['mean'] is not None else np.nan for v in vals],color=COLORS)
        ax.errorbar(range(6),[v['mean']/scale if v['mean'] is not None else np.nan for v in vals],
                    yerr=[v['half_width']/scale if v['half_width'] is not None else 0 for v in vals],
                    fmt='none',ecolor='#263544',capsize=4,lw=1)
        ax.set_xticks(range(6),[f"{n}\nn={groups[k]['successes']}" for n,k in zip(NAMES,MAIN)],fontsize=8)
        ax.set_title(title,fontsize=11)
        ax.grid(axis='y',alpha=.15)
    fig.suptitle('Smaller scenarios · success-conditioned means and 95% t intervals',fontsize=14,weight='bold')
    fig.text(.5,.065,'Different success subsets: do not interpret these as paired speed rankings. See outcome counts.',ha='center',fontsize=9)
    fig.subplots_adjust(bottom=.16,top=.90,hspace=.35,wspace=.25)
    paths += save_figure(fig,folder,'algorithm_performance')

    fig,ax=plt.subplots(figsize=(10,5.5))
    bottom=np.zeros(6)
    for status,color in [('success','#2c8276'),('exhausted','#8c9ba5'),('time_limit','#df9b4d'),
                          ('memory_limit','#b65567'),('depth_cutoff','#927ba5')]:
        counts=np.array([groups[k]['statuses'].get(status,0) for k in MAIN])
        ax.bar(NAMES,counts,bottom=bottom,label=status,color=color)
        bottom+=counts
    ax.set(title='Every seeded scenario counted, including incomplete searches',ylabel='Scenario count',ylim=(0,26))
    ax.legend(loc='upper center',bbox_to_anchor=(.5,-.12),ncol=3,frameon=False,fontsize=9)
    fig.subplots_adjust(bottom=.28,top=.90)
    paths += save_figure(fig,folder,'algorithm_outcomes')

    rows=[next(r for r in data['assigned_rows'] if r['seconds_limit']==60 and r['algorithm']==a
               and r['heuristic']=='custom') for a in ['bfs','ucs','dls','ids','greedy','astar']]
    fig,axes=plt.subplots(1,2,figsize=(11,5.5))
    for ax,key,title,scale in zip(axes,['expanded','peak_bytes'],['Observed nodes expanded','Peak traced allocations (MiB)'],[1,1024**2]):
        ax.bar(NAMES,[r[key]/scale for r in rows],color=COLORS)
        ax.set(title=title,yscale='log')
        ax.tick_params(axis='x',labelsize=8)
        for i,r in enumerate(rows):
            ax.text(i,r[key]/scale*1.15,{'success':'solved','time_limit':'timeout','memory_limit':'memory'}[r['status']],
                    ha='center',fontsize=8)
    fig.suptitle('Assigned city · preserved 60 s / 64 MiB experiment',weight='bold')
    fig.text(.5,.075,'Censored bars show observed work, not effort required for a solution. Only Greedy and custom A* solved.',ha='center',fontsize=8)
    fig.subplots_adjust(bottom=.19,top=.85,wspace=.25)
    paths += save_figure(fig,folder,'assigned_performance')

    labels=['astar/nearest','astar/farthest','astar/tour_only','astar/no_recovery','astar/custom']
    fig,axes=plt.subplots(1,2,figsize=(11,5.8))
    for ax,key,title in zip(axes,['expanded','cost'],['Expanded nodes (successful scenarios)','Solution cost (successful scenarios)']):
        means=[groups[k]['successful'][key]['mean'] for k in labels]
        errors=[groups[k]['successful'][key]['half_width'] or 0 for k in labels]
        ax.bar(range(5),means,color=['#a8bbc4']*4+['#176b78'])
        ax.errorbar(range(5),means,yerr=errors,fmt='none',color='#263544',capsize=3)
        ax.set_xticks(range(5),['Nearest','Farthest','No terrain\nsurcharge','No depot\nrecovery','Full custom'],rotation=15,fontsize=8)
        ax.set_title(title,fontsize=11)
    fig.suptitle('Heuristic baselines and component ablation · 95% t intervals',weight='bold')
    diffs=data['paired_ablation']
    note='; '.join(f"{k}: paired extra expansions {v['expansion_difference_ci']['mean']:.2f} (n={v['n']})"
                  for k,v in diffs.items() if v['n'])
    fig.text(.5,.075,note,ha='center',fontsize=8)
    fig.subplots_adjust(bottom=.26,top=.85,wspace=.25)
    paths += save_figure(fig,folder,'heuristic_ablation')
    return paths
