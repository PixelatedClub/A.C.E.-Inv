"""Self-contained, printable A.C.E. browser reports. No external dependencies."""
from datetime import datetime
from html import escape
import math
import json
from pathlib import Path


def clean(value):
    return str('' if value is None else value).replace('\u2014', ', ')


def text(value):
    return escape(clean(value), quote=True)


def table(columns, rows):
    header=''.join('<th scope="col">'+text(c)+'</th>' for c in columns)
    # Keep complete data in inert JSON; create only the visible page's cells.
    payload=json.dumps([[text(r.get(c,'')) for c in columns] for r in rows],ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return ('<div class="paged-table"><div class="pager"><button type="button" data-step="-1">Previous</button>'
            '<span class="page-status" role="status"></span><button type="button" data-step="1">Next</button></div>'
            '<div class="scroll"><table style="min-width:'+str(max(420,len(columns)*140))+'px"><thead><tr>'+header+'</tr></thead><tbody></tbody></table></div>'
            '<script type="application/json" class="table-data">'+payload+'</script></div>')


def pie(sheet):
    rows=[r for r in sheet['rows'] if float(r.get('Total Units',0))>0]
    total=sum(float(r['Total Units']) for r in rows)
    if not total:return '<p>No recorded units to chart.</p>'
    colors=['#17617D','#E87722','#237334','#11A4CF','#9B2793','#777777']
    paths=[];legend=[];angle=-math.pi/2
    for i,row in enumerate(rows):
        value=float(row['Total Units']);end=angle+2*math.pi*value/total;color=colors[i%len(colors)]
        label=f"{row['Group']}: {value:,.0f} units ({value/total:.1%})"
        if value==total:
            shape=f'<circle cx="160" cy="160" r="145" fill="{color}"><title>{text(label)}</title></circle>'
        else:
            x,y=160+145*math.cos(angle),160+145*math.sin(angle)
            ex,ey=160+145*math.cos(end),160+145*math.sin(end)
            shape=f'<path d="M160 160 L{x:.4f} {y:.4f} A145 145 0 {int(end-angle>math.pi)} 1 {ex:.4f} {ey:.4f} Z" fill="{color}"><title>{text(label)}</title></path>'
        paths.append(shape);legend.append(f'<li><span style="background:{color}"></span>{text(label)}</li>');angle=end
    return '<div class="chart"><svg viewBox="0 0 320 320" role="img" aria-label="'+text(sheet['sheet_name'])+'">'+''.join(paths)+'</svg><ul>'+''.join(legend)+'</ul></div>'


def write_activity_html(path, report, *, title='A.C.E. Inventory Activity Report', org_line='Resource Management Flight, Detachment 005'):
    p=report['presentation'];s=report['summary'];details=report['sheets'][1:]
    period=f"{report['start_date']} through {report['end_date']}"
    generated=datetime.now().astimezone().strftime('%B %d, %Y %I:%M %p %Z')
    nav='<nav><a href="#summary">Summary</a>'+''.join(f'<a href="#sheet{i}">{text(d["sheet_name"])}</a>' for i,d in enumerate(details,1))+'</nav>'
    card_html=lambda metrics: ''.join('<div class="card"><span>'+text(k)+'</span><strong>'+text(v)+'</strong></div>' for k,v in metrics)
    definitions=[('sku_count','Inventory Lines'),('total_units','Total Units'),('available_units','Units Available'),('checked_out_units','Units Checked Out'),('lost_rows','Lost Barcodes'),('retired_rows','Retired Barcodes'),('cadet_count','Saved Cadets')]
    cards=card_html([(label,report['dashboard'][key]) for key,label in definitions]) if 'dashboard' in report else ''
    period_labels={'Checkouts':'Checkout Transactions','Cadets checked out':'Cadets With Checkouts During Period','Net units':'Net Stock Adjustments'}
    activity_cards=card_html([(period_labels.get(k,k),v) for k,v in p['metrics']])
    sections=[]
    for i,d in enumerate(details,1):
        sections.append(f'<section id="sheet{i}"><h2>{text(d["sheet_name"])}</h2>'+('<p>'+text(d['note'])+'</p>' if d.get('note') else '')+table(d['columns'],d['rows'])+(pie(d) if d.get('pie') else '')+'</section>')
    summary='<section id="summary"><h2>Current A.C.E. Dashboard</h2><p class="note">Same definitions as the application dashboard, captured when this report was generated. This file is a snapshot and does not refresh when A.C.E. changes.</p><div class="cards">'+cards+'</div><h2>BLUF</h2><p>'+text(p['bluf'])+'</p><h2>Activity During Reporting Period</h2><p class="note">'+text(period)+'. Activity totals are historical events, not current stock or currently issued items.</p><div class="cards">'+activity_cards+'</div><h2>Daily Activity</h2>'+table(p['daily_columns'],p['daily_rows'])+'<h2>Major Activities</h2><p>'+text(p['major_activities'])+'</p><p class="note">Activity covers '+text(period)+'. Current inventory, loans and mapping coverage reflect the saved database at generation time. Stock adjustments include corrections and are not necessarily new receipts. Zero-stock placeholders are not physical inventory additions. Checkout counts are item transactions, not uniform sets or unique cadets. No activity is inferred for days without saved records.</p></section>'
    css='''body{margin:0;background:#f0f3f6;font:15px Arial,sans-serif;color:#16283d}header{background:#0c2340;color:white;padding:24px 30px}h1{margin:0 0 10px;font-size:28px}nav{display:flex;flex-wrap:wrap;gap:8px;padding:16px 30px;background:white;position:sticky;top:0;z-index:2;border-bottom:1px solid #ddd}a{color:#0c2340;padding:7px 10px;background:#eaf1f7;border-radius:4px;text-decoration:none}main{max-width:1300px;margin:auto;padding:20px}section{background:white;padding:24px;margin-bottom:20px;border-radius:7px;scroll-margin-top:150px}h2{margin-top:0;border-bottom:3px solid #e87722;padding-bottom:10px;font-size:21px}.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:20px}.card{background:#eaf1f7;padding:16px;text-align:center}.card span{display:block;font-size:12px;text-transform:uppercase}.card strong{font-size:30px;display:block;margin-top:8px}p{line-height:1.6;white-space:pre-line}.note{font-size:13px;color:#526170}.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:13px}th{background:#0c2340;color:white;text-align:left;white-space:nowrap;padding:12px}td{padding:10px;vertical-align:top;min-width:105px;max-width:420px;white-space:pre-line;border-bottom:1px solid #ddd}tr:nth-child(even){background:#eaf1f7}.chart{display:flex;gap:24px;align-items:center;flex-wrap:wrap;margin-top:20px}.chart svg{width:340px;max-width:100%}.chart ul{list-style:none;padding:0}.chart li{margin:12px 0}.chart li span{display:inline-block;width:14px;height:14px;margin-right:8px}@media(max-width:650px){.cards{grid-template-columns:repeat(2,1fr)}main{padding:10px}section{padding:16px}}@media print{nav{display:none}body{background:white}section{break-before:page}.scroll{overflow:visible}table{font-size:9px}th,td{min-width:0;padding:4px;overflow-wrap:anywhere}thead{display:table-header-group}}'''
    css+='''main>section:not(#summary){display:none}.pager{display:flex;align-items:center;gap:12px;margin:12px 0}.pager button{padding:8px 14px;cursor:pointer}.page-status{font-size:13px;color:#526170}nav a[aria-current="page"]{background:#0c2340;color:white}.scroll{max-height:65vh;overflow:auto}thead{position:sticky;top:0}table{table-layout:fixed}td,th{overflow-wrap:anywhere}th{white-space:normal}td{min-width:0}section[hidden]{display:none!important}@media print{main>section{display:block!important}.pager{display:none}.scroll{max-height:none;overflow:visible}thead{position:static}}'''
    script='''<script>
(()=>{
const PAGE_SIZE=75, states=new WeakMap();
function render(box,all=false){
 let state=states.get(box);
 if(!state){state={rows:JSON.parse(box.querySelector('.table-data').textContent),page:0};states.set(box,state);}
 const pages=Math.max(1,Math.ceil(state.rows.length/PAGE_SIZE));
 state.page=Math.min(Math.max(state.page,0),pages-1);
 const start=all?0:state.page*PAGE_SIZE, end=all?state.rows.length:Math.min(start+PAGE_SIZE,state.rows.length);
 const cols=box.querySelectorAll('th').length;
 box.querySelector('tbody').innerHTML=state.rows.slice(start,end).map(row=>'<tr>'+row.map(cell=>'<td>'+cell+'</td>').join('')+'</tr>').join('')||'<tr><td colspan="'+cols+'">No records during this reporting period.</td></tr>';
 box.querySelector('.page-status').textContent=state.rows.length?('Rows '+(start+1)+'-'+end+' of '+state.rows.length.toLocaleString()+' | Page '+(state.page+1)+' of '+pages):'0 records';
 box.querySelectorAll('[data-step]').forEach(button=>{button.disabled=Number(button.dataset.step)<0?state.page===0:state.page>=pages-1;button.onclick=()=>{state.page+=Number(button.dataset.step);render(box);box.querySelector('.scroll').scrollTop=0;};});
}
function show(){
 const requested=location.hash.slice(1)||'summary';
 const sections=Array.from(document.querySelectorAll('main>section'));
 const active=sections.find(s=>s.id===requested)||sections[0];
 sections.forEach(section=>{section.hidden=section!==active;section.style.display=section===active?'block':'none';section.querySelectorAll('.paged-table').forEach(box=>{if(section===active){render(box);}else{box.querySelector('tbody').replaceChildren();}});});
 document.querySelectorAll('nav a').forEach(a=>{if(a.hash==='#'+active.id)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});
}
addEventListener('hashchange',show);
addEventListener('beforeprint',()=>{document.querySelectorAll('main>section').forEach(s=>s.hidden=false);document.querySelectorAll('.paged-table').forEach(box=>render(box,true));});
addEventListener('afterprint',show);
show();
})();</script>'''
    doc='<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+text(title)+'</title><style>'+css+'</style><header><h1>'+text(title)+'</h1><div>'+text(org_line)+'</div><p>'+text(period)+'. Generated '+text(generated)+'.</p></header>'+nav+'<main>'+summary+''.join(sections)+'</main><noscript><p>Enable JavaScript to browse the report tables. All report data is embedded in this file.</p></noscript>'+script+'</html>'
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(doc,encoding='utf-8');return path
