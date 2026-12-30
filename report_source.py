import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
import textwrap
import json,sys
from pathlib import Path
evidence=None
if len(sys.argv)==2:
    folder=Path(sys.argv[1])
    before,after,source,restored=[json.loads((folder/(n+'.json')).read_text()) for n in ('before','after','original','restored')]
    if source!=restored: raise ValueError("Restore mismatch")
    def nodes(plan):
        yield plan
        for child in plan.get('Plans',[]): yield from nodes(child)
    def describe(plan):
        tree=list(nodes(plan['Plan']))
        access=next((n['Node Type'] for n in tree if n.get('Relation Name')=='monthly'),'see scan nodes')
        joins=', '.join(dict.fromkeys(n['Node Type'] for n in tree if 'Join' in n['Node Type'] or n['Node Type']=='Nested Loop'))
        return f"{access}, {plan['Execution Time']:.3f} ms, {joins}"
    evidence="Before indexing: "+describe(before)+". After indexing: "+describe(after)+". Both returned the same 12 rows. A market filter can favour an index, while the computed month key limits range pruning. A merge join pairs sorted inputs. Nested loops probe the inner input for each outer row. These single-run timings may reflect caching."
    recovery=f"All seven counts and {len(source[1])} case history rows matched after restore, including {source[0]['audit']} audit rows."
pdf=PdfPages("Group7-Report.pdf")
navy='#122e44';teal='#006f68';gray='#446070';pale='#e7f4f2';gold='#aa4c21'
def txt(x,y,s,size=10,b=False,col=navy,align='left'):
    return ax.text(x,y,s,ha=align,va='top',fontsize=size,weight='bold' if b else 'normal',color=col)
def box(x,y,w,h,c):
    ax.add_patch(Rectangle((x,y),w,h,color=c,lw=0))
def line(x,y,X,Y):
    ax.plot([x,X],[y,Y],color=gray,lw=.85)
def start(n,title,kicker):
    global fig,ax,num
    num=n
    fig=plt.figure(figsize=(8.3,11.7))
    ax=fig.add_axes([0,0,1,1],xlim=(0,600),ylim=(845,0))
    ax.axis('off')
    box(0,0,600,8,teal)
    txt(40,29,'SHAGGAR INSTITUTE OF TECHNOLOGY     /     CS2030     /     FALL 2026',8,True,teal)
    txt(560,29,'A   /   07',9,True,teal,'right')
    txt(40,60,title,22,True)
    txt(40,96,kicker,10,False,gray)
    line(40,795,560,795)
    txt(40,807,'ETHIOPIAN MARKET PRICE MONITOR     /     SECTION A     /     GROUP 7',8,True,gray)
    txt(560,807,f'{n:02}    /    05',8,True,teal,'right')
def para(y,title,body):
    txt(40,y,title,12,True,teal)
    lines=textwrap.wrap(body,94)
    for i,t in enumerate(lines): txt(40,y+21+i*14,t,9.7)
    return y+35+14*len(lines)
def table(y,widths,rows):
    for i,row in enumerate(rows):
        box(40,y,520,24,navy if i==0 else pale if i%2 else '#f5f8f9')
        x=40
        for w,s in zip(widths,row):
            txt(x+7,y+6,s,9,i==0,'white' if not i else navy)
            x+=w
        y+=24
    return y+17
def end(y):
    print(num,y)
    fig.canvas.draw()
    for t in ax.texts:
        if t.get_window_extent().x1>fig.bbox.width*.958:print('wide',t.get_text())
    pdf.savefig(fig)

    plt.close(fig)
start(1,'Ethiopian Market Price Monitor','Beans (fava)   /   Ebinat and Ginnir   /   Retail prices in ETB per 100 KG   /   2025')
box(40,128,520,81,pale)
txt(55,141,'Q3 had the largest mean absolute gap',16,True,teal)
txt(55,169,'The average reached 2,676 ETB per 100 KG. September alone accounted for',10)
txt(55,185,'3,533 ETB of the quarter’s combined gap of 8,028 ETB.',10)
txt(40,230,'Monthly retail prices',12,True)
txt(560,232,'ETB per 100 KG',9,False,gray,'right')
chart=fig.add_axes([.145,.487,.76,.186])
for values,color,name in [([7556,8842,9475,11066,10527,9833,11296,12499,12733,12529,10115,10243],teal,'Ebinat'),([9500,9800,9900,10000,10000,10000,9800,9500,9200,9500,10000,10000],gold,'Ginnir')]:
    chart.plot(range(12),values,'o-',color=color,label=name,ms=4,lw=2)
chart.set_xticks(range(12),'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())
chart.set_yticks([7500,9000,10500,12000,13500])
chart.grid(axis='y',alpha=.22)
chart.tick_params(labelsize=8,length=0,pad=5)
chart.spines[:].set_visible(False)
chart.legend(frameon=False,ncol=2,fontsize=8,loc='upper left')
y=table(466,[90,235,90,105],[['Quarter','Absolute monthly gaps','Matched','Mean gap'],['Q1','1,944    /    958    /    425','3 of 3','1,109.00'],['Q2','1,066    /    527    /    167','3 of 3','586.67'],['Q3','1,496    /    2,999    /    3,533','3 of 3','2,676.00'],['Q4','3,029    /    115    /    243','3 of 3','1,129.00']])
y=para(y,'Comparison rule','The two markets have qualifying observations in all 12 months. We select commodity 104, Ebinat 492 and Ginnir 3663, with the exact flag actual. We use recorded ETB prices without conversion. Signed differences show market direction. Averaging their absolute values prevents opposite signs from cancelling out.')
y=para(y,'Source and attribution','World Food Programme, WFP Price Database via HDX, course snapshot of 28 November 2026. CC BY 3.0 IGO. The repository includes the course files under shorter names, source URLs and licence in data/Data_Source.txt. All comparisons are derived results.')
end(y)
start(2,'Relational design','Each parent can exist without children. Each child references one parent on each incoming link.')
def entity(x,y,w,name,fields):
    box(x,y,w,58,pale);txt(x+8,y+8,name,10,True,teal)
    for i,t in enumerate(fields): txt(x+8,y+26+i*13,t,8)
entity(40,138,150,'Commodity',['PK  commodity_id','Name and category'])
entity(246,138,141,'Series',['PK  series_id','FK  commodity_id'])
entity(438,138,122,'Market',['PK  market_id','Area and location'])
entity(246,251,141,'Observation',['PK  id','FK  series_id, market_id'])
entity(40,251,150,'Review case',['PK  case_id','FK  observation_id'])
entity(40,362,150,'Resolution audit',['PK, FK  case_id','Reviewer and time'])
for x,X,y,a,b in [(190,246,166,'1','0..*'),(190,246,279,'0..*','1')]:
    line(x,y,X,y);txt(x+3,y-14,a,8);txt(X-4,y-14,b,8,False,navy,'right')
for x,y,Y,m in [(316,196,251,'0..*'),(115,309,362,'0..1')]:
    line(x,y,x,Y);txt(x+5,y+3,'1',8);txt(x+5,Y-13,m,8)
line(499,196,499,279);line(499,279,387,279);txt(505,201,'1',8);txt(393,265,'0..*',8)
txt(223,345,'Participation',11,True,teal)
for i,t in enumerate(['A series belongs to one commodity. Each price links','one market to one series. A price may have many','cases over time, with at most one open. Open cases','have no audit row. A resolved case has exactly one.']): txt(223,366+i*14,t,9)
y=para(452,'Row definitions','A market is a WFP directory entry. A commodity describes one source product. A series fixes product, unit, price type and currency. An observation records one day-15 monthly quote per market, series and flag. A case holds one review request and its outcome. An audit row records the decision, reason, actor and time of resolution.')
y=para(y,'Candidate keys and closure','In Observation, let I denote id and K denote (observed, market_id, series_id, priceflag). The dependencies are I → K, price, usdprice and K → I. Thus I+ contains every attribute. K+ obtains I and then both amounts. Removing any member of K prevents derivation of I. No smaller determinant exists under these dependencies, so I and K are the candidate keys. Every nontrivial determinant is a superkey, satisfying BCNF.')
y=para(y,'Lossless decomposition and preservation','Extracting Market on market_id, Series on series_id and Commodity on commodity_id is lossless because each shared identifier is a key of its extracted table. The natural series tuple also uniquely identifies series_id. Directory, product, series and observation dependencies remain enforceable within their tables. Foreign keys enforce participation on the child side.')
end(y)
start(3,'Import and reporting logic','The offline run uses both complete course CSVs. Source IDs are distinct from generated observation IDs.')
y=table(132,[176,90,254],[['Validated input','Count','Interpretation'],['Market directory','327','129 markets appear in the price file'],['Commodity identifiers','96','One name and category per ID'],['Distinct series','119','Unit, price type and currency retained'],['Price observations','66,125','January 2000 to September 2026'],['Rejected source rows','0','Checksums and validation passed']])
y=para(y,'Repeatable import','The loader checks both SHA-256 digests and validates identifiers, dates, flags, amounts and directory fields. One market lacks area and coordinate data, affecting five price rows. Blank optional fields become NULL. In-memory tests reject one duplicate and one negative amount. PostgreSQL stages validated prices with COPY and uses unique keys with ON CONFLICT DO NOTHING. An advisory lock serializes imports. A refresh rebuilds monthly summaries in the same transaction.')
y=para(y,'History and changes','A recursive calendar generates an integer for every month in range. A left join preserves absent quotes. LAG reads the previous calendar row at one market. An absolute movement of at least 1,000 ETB qualifies. Ebinat had five such changes. Its largest drop was 2,414 ETB, from 12,529 in October to 10,115 in November. January has no prior row in the range.')
y=para(y,'Market comparison and relational algebra','Let P be the price view restricted to the chosen series, flag and months. Define E = σ market_id=492 (P) and G = σ market_id=3663 (P). Rename their price fields e and g, then join E and G on calendar month. Project month, both source IDs, e, g and e − g. EXCEPT removes matched months from the calendar to list exclusions. Group by calendar quarter and keep only three distinct matched months.')
y=para(y,'Coverage and edge case','The directory is crossed with the requested flags before a left join. Distinct months are counted per flag and across the selection without double counting. Removing Ebinat’s February price in a temporary copy suppresses Q1, preserves Q2 through Q4 and prevents a January-to-March change. The original files remain intact.')
end(y)
start(4,'Review workflow and permissions','A case preserves the original observation. The source price remains available after a decision.')
y=para(134,'Case for review','September contributes the largest gap to Q3. Ebinat recorded 12,733 and Ginnir 9,200 ETB per 100 KG. The live script looks up Ebinat by source keys, files a high-priority case and requests follow-up with the market reporter. Its reason is marked [TEST]. The difference warrants checking but cannot establish a data error.')
y=table(y,[110,210,200],[['Role','Permitted','Restricted'],['Analyst','Reports, source, case status','No filing or resolution'],['Reviewer','Queue, file, resolve, read','No source or audit changes'],['Importer','Read and insert source, refresh','No case or audit writes']])
y=para(y,'Enforcement in PostgreSQL','A non-login role owns the schema. Application users receive named group roles. Public function execution is revoked. Privileged routines use a fixed search path and qualified names. The session login identifies the reviewer. The Python client binds values through psycopg and uses external credentials. Live negative tests expect SQLSTATE 42501.')
y=para(y,'One open case and one decision','Filing locks the observation and returns the current case ID on a repeat request. A partial unique index prevents two open cases per observation. The queue lists high priority first, then oldest timestamp and case ID. A decision must be Keep, Follow up or Insufficient evidence, with a nonblank reason. A trigger inserts the audit record even when a resolution is written outside Python.')
y=para(y,'Concurrent writers and rollback','At READ COMMITTED the first conditional UPDATE locks the case. The second session waits and rechecks the open predicate after the commit. It then matches zero rows. The live test observes the wait with pg_blocking_pids and checks one audit row. A forced division by zero after a write must roll back both changes. Reimport must leave counts and review history unchanged.')
y=para(y,'Verification results','The live verification script confirmed SQLSTATE 42501 for denied operations, one committed decision and audit, rollback, direct SQL auditing and unchanged review history after reimport. See verify_pg.txt for the test output.' if evidence and Path('verify_pg.txt').exists() and 'PASS one committed' in Path('verify_pg.txt').read_text(encoding='utf8',errors='ignore') else 'The offline run checks data and report SQL using SQLite. The PostgreSQL roles, trigger, concurrency and rollback require the live run described in the README. Its transcript is separate from the offline results.')
end(y)
start(5,'Performance, recovery and impact','The history comparison uses the same series, market, date range and flag in both runs.')
y=para(134,'Fixed-plan experiment','The test runs the same Ebinat history SQL twice on one repeatable-read snapshot, before and after indexing monthly by market, year, flag, series and month. EXPLAIN ANALYZE records actual rows, loops, timings and buffers. Both result sets must have the same 12 rows. The temporary index is rolled back after measurement.')
y=para(y,'History plan comparison',evidence or 'An index can narrow the candidate rows by market. A sequential scan may still cost less for a small table or a broad filter. The calculated month expression can also limit index use. A hash join builds a lookup table, a nested loop probes for each outer row and a merge join consumes ordered inputs. Use the captured nodes and row counts to explain the actual choice. No execution timings were measured offline.')
y=para(y,'Restore and crash recovery',(recovery+' ' if evidence else '')+'The script runs pg_dump in custom format and restores into a new database on the same cluster, where the roles already exist. It compares seven relation counts and ordered case history with audit details. With normal durable commits, PostgreSQL flushes the commit record to write-ahead log before acknowledging success. After a crash it replays logged changes from the checkpoint, including the case and audit writes, even if data pages were still in memory.')
y=para(y,'Coverage and responsible use','Only five of 39 Amhara directory markets have qualifying 2025 actual prices for this series. All five have 12 months. The other 34 cannot be treated as zero-price markets. A two-market comparison cannot represent the region. Procurement teams could divert food assistance away from households if missing or incomparable prices were misread. Separate access rights protect both quotes and the history of accountability.')
y=para(y,'Technology choice','A star schema could support repeated monthly rollups with market, series and calendar dimensions around an observation fact table. It simplifies area and quarter grouping but adds refresh and dimension maintenance. For 66,125 observations the normalized tables and a refreshed monthly view keep review links direct and avoid maintaining a second reporting store.')
y=para(y,'Team responsibilities','Nardos • design     Getnet • import     Beamlak • reports     Guluma • reviews     Nati • Python and access     Miraj • performance and recovery. The README maps each assignment to code and a test.')
end(y)
pdf.close()
