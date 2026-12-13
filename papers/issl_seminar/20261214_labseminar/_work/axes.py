from pathlib import Path
from zipfile import ZipFile
from lxml import etree as E
from pptx import Presentation
from pptx.util import Inches as I,Pt
from pptx.enum.text import PP_ALIGN
from build_first4 import text,box,line,notes,NAVY,LIGHT,BLUE,TEAL,GRAY,BORDER,WHITE
exec('ns='+Path('native_math.py').read_text('utf-8-sig').split('ns=dict(')[1].split('def txt')[0].join(['dict(','']))
src='before_axes.pptx'
p=Presentation(src)
names={id(s):str(s.partname)[1:] for s in p.part.package.iter_parts()}
mods={}
def obj(i):return next(s for s in l.shapes if s.shape_id==i)
def edit(i,v):
 ts=obj(i)._element.xpath('.//a:t')
 for j,t in enumerate(ts):t.text=v if not j else ''
 obj(i).name=v[:62]
def pos(i,x,y,w,h):
 s=obj(i);s.left=I(x);s.top=I(y);s.width=I(w);s.height=I(h)
def save():
 for part in [l.part,l.notes_slide.part]:mods[names[id(part)]]=part.blob
l=p.slides[8]
edit(13,'従来式では、同じ太陽面なら基準切片 b₀ は共通と仮定')
edit(39,'課題　同じ面に太陽が当たっても、表面特性が異なると、必要な基準切片 b₀ はケースごとに変わった。')
edit(26,'b₀ は機器の発熱によるずれを除いた切片。温度感度 a の単位は µrad/K、切片・発熱係数は µrad。')
prev=l.notes_slide.notes_text_frame.text
notes(l,prev.replace('下の厳密な式は発熱をどう扱うか質問されたときに参照する。','下の式では機器発熱の寄与を分けた後の基準切片 b₀ を太陽面ごとに置いた。ただし同じ太陽面でも表面特性が変わると必要な b₀ はケースごとに異なり、別条件にそのまま適用しにくい。そこで外板2点では区別できない温度分布に着目する。'))
save()
l=p.slides[10]
for i in (5,6,8,9,10,25,38):
 el=obj(i)._element;el.getparent().remove(el)
for a in l._element.xpath('.//*[local-name()="AlternateContent"]'):
 if a.find('.//{*}cNvPr').get('id')=='7':a.getparent().remove(a)
edit(3,'今回の予測式では、照射面によらず x・y 両方向の指向ずれを予測する')
edit(2,'今回検証する予測モデル　｜　内部構造・機器追加モデル')
box(l,1.1,3.22,24.4,3.28,LIGHT,None,True)
line(l,16.3,3.6,16.3,6.11,BORDER,2)
def label(v,x,y,w,c,sz=28,b=True):
 t=text(l,v,x,y,w,.71,sz,c,b)
 for a in t.text_frame.paragraphs:a.line_spacing=1.;a.space_after=Pt(0)
 return t
sh={}
def sigma(axis):
 global color
 color=gray
 return '<m:nary><m:naryPr><m:chr m:val="∑"/><m:limLoc m:val="subSup"/>'+ctrl()+'</m:naryPr><m:sub>'+r('j=1')+'</m:sub><m:sup>'+r('7')+'</m:sup><m:e>'+expr('k_'+axis+',j I_j',gray)+'</m:e></m:nary>'
for axis,y in [('x',3.31),('y',4.86)]:
 s=text(l,' ',1.89,y,14.26,1.5,34)
 sh[axis]=s._element
 eq(axis,37,lambda:expr('^θ_'+axis+' =')+expr('a_'+axis+' ΔT_'+axis,blue)+(expr('+ c_y R_y',purple) if axis=='y' else '')+expr('+ d_'+axis+' ΔT_m,'+axis,green)+expr('+',gray)+sigma(axis))
 s.name=axis+'方向の予測式'
for j,(v,c) in enumerate([('外板間の温度差',blue),('内部リブの温度偏差（y のみ）',purple),('STT取付面内の温度差',green),('7機器の発熱状態（ON＝1、OFF＝0）',gray)]):
 label(v,16.9,3.55+.72*j,8.58,c)
label('y 方向の例　｜　前ページの例 B では、外板間の温度差は 30 − 20 ＝ ＋10 K',1.15,6.73,24,nav)
edit(12,'内部リブの温度偏差')
edit(13,'リブの位置で、外板温度を直線で結んだ値と比べる')
edit(29,'STT取付面内の温度差')
edit(40,'＋y 側の温度から −y 側の温度を引く')
label('28 − 25 ＝ ＋3 K',8.34,7.73,4.61,purple)
label('23 − 27 ＝ −4 K',20.56,7.73,4.73,green)
label('＋y 側　23°C',19.92,8.98,5,green)
label('−y 側　27°C',19.92,10.38,5,green)
edit(42,'両軸とも基準切片 b₀ をゼロとし、軸ごとに求めた係数を異なる照射面で共通に使う。')
edit(43,'温度差は各軸の正側から負側を引く。m はSTT取付面。以降は y 方向を例に、係数の軸添字を省略する。')
prev=l.notes_slide.notes_text_frame.text
notes(l,'目安　1分20秒\n従来の支配軸・非支配軸の切り替えをやめ、毎時刻に両方の式を計算する。係数は軸別に推定する。青の外板、緑の取付面、機器の発熱は両軸に共通。紫のリブ温度偏差だけが y 方向の式に入る。ここからは y を例に説明する。例 B のリブは中央にあると仮定し、外板の補間値25℃より3 K高い。取付面は＋y側から−y側を引くので−4 K。\n\n補足・質疑用\nx は±X直射12条件で検証した候補。両軸の直射比較では x を直射42条件、y を±Y直射30条件で同定。斜め入射の x に y 方向の温度項も加えた試行は別の検討。p.12の10係数とその後の精度は y の例。\n'+prev[prev.index('内部構造・機器追加モデル'):])
save()
with ZipFile(src) as z,ZipFile('axes.pptx','w') as out:
 for f in z.infolist():out.writestr(f,mods.get(f.filename,z.read(f)))
print(mods.keys())
