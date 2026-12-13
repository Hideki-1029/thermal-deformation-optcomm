from pptx import Presentation
from pptx.util import Inches as I, Pt
from zipfile import ZipFile
from lxml import etree as E
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
from collections import Counter
src='before_font28.pptx'
p=Presentation(src)
names={id(s):str(s.partname)[1:] for s in p.part.package.iter_parts()}
mods={}
def obj(i):return next(s for s in l.shapes if s.shape_id==i)
def pos(i,x=None,y=None,w=None,h=None):
 s=obj(i)
 for k,v in zip(['left','top','width','height'],[x,y,w,h]):
  if v!=None:setattr(s,k,I(v))
def rewrite(i,v):
 ts=obj(i)._element.xpath('.//a:t')
 for j,t in enumerate(ts):t.text=v if j==0 else ''
def tight(s):
 tf=s.text_frame
 tf.margin_top=tf.margin_bottom=0
 for a in tf.paragraphs:
  a.line_spacing=1.;a.space_after=Pt(2);a.space_before=Pt(0)
def resize(root):
 count=0
 for r in root.xpath('.//a:rPr|.//a:defRPr'):
  c=(r.xpath('./a:solidFill/*/@val') or [''])[0] if hasattr(r,'xml') else ''
  if c in ['666F79','808080','7F7F7F']:continue
  if int(r.get('sz','0'))<2800:r.set('sz','2800');count+=1
 return count
for n,l in enumerate(list(p.slides)[:23],1):
 if n in (1,2,7,18):continue
 for s in l.shapes:
  if s.has_chart:
   part=s.chart.part
   root=s.chart._chartSpace
   for a in root.xpath('.//a:defRPr|.//a:rPr|.//a:endParaRPr'):
    if int(a.get('sz','0'))<2800:a.set('sz','2800')
   mods[names[id(part)]]=part.blob
  if not s.has_text_frame:continue
  if resize(s._element) and s.text.strip():
   tight(s)
   if s.height<I(.55):s.height=I(.55)
 if n==5:
  rewrite(27,'構成に応じて、予測に使う温度と係数を見直す。')
 if n==6:
  rewrite(5,'STTとLCTは対向面、捕捉カメラ（CCD）はLCTの隣')
  pos(5,1.12,3.39,14.4,.65)
  pos(14,7.48,9.45,1.38,.8);pos(15,7.48,9.59,1.38,.62)
  pos(23,10.54,6.22,3.7,2.52)
  pos(25,14.95,3.25,10.88,4.82)
  pos(26,15.21,3.55,10.6,.7)
  pos(32,15.01,7.34,2.43,.6)
  pos(33,17.24,7.29,2.63,.7)
  pos(34,18.16,6.58,2.67,.68)
  for i,y,lines in [(35,4.38,['星で測れる角度差','STTとCCD']), (36,6.12,['別途評価する差','CCDと送信光軸'])]:
   pos(i,20.74,y,5.1,1.43)
   for t,v in zip(obj(i)._element.xpath('.//a:t'),lines):t.text=v
  rewrite(38,'星観測後は温度から指向ずれを予測')
  pos(38,15.2,9.26,10.5,.75);pos(41,15.2,11.33,10.8,2.43)
 if n==8:
  for i in [14,33,16,35,48]:pos(i,y=5.87 if i in [14,33] else 11.26,h=.6)
  for i in [56,58,60,62,64,66]:
   x=obj(i-1).left/914400-(.49 if i in [58,62,66] else .13)
   y=obj(i-1).top/914400-.04
   pos(i-1,x,y,1.58,.65);pos(i,x,y+.06,1.58,.6)
  for i,x,y,w in [(29,10.96,9.67,1.22),(30,12.81,10.06,1.68),(31,12.89,7.77,1.36)]:
   pos(i,x,y,w,.64);s=obj(i);tf=s.text_frame;tf.margin_left=tf.margin_right=0;tf.vertical_anchor=MSO_ANCHOR.MIDDLE
   for a in tf.paragraphs:a.alignment=PP_ALIGN.CENTER
 if n==11:
  pos(8,y=5.22,h=.57);pos(32,x=15.99,w=1.96)
 if n==12:
  for i in range(19,65,5):
   pos(i,w=4.44);pos(i+1,x=19.69,w=.85)
 if n==14:
  rewrite(18,'取付面の温度差なし')
 if n==4:
  from build_first4 import text
  from pptx.dml.color import RGBColor
  pos(29,x=19.39);pos(5,w=18.15);pos(7,x=4.35);pos(8,x=4.35);pos(6,x=1.22)
  for r in obj(7)._element.xpath('.//a:rPr'):r.set('spc','-115')
  for label,x,y,w,h,color in [('走査範囲',19.44,1.56,2.14,.62,'BC6500'),('補正後の\n走査範囲',23.56,1.94,2.54,1.1,'C62929'),('不確定領域',22.64,3.79,2.91,.66,'00805A')]:
   t=text(l,label,x,y,w,h,28,color,True,PP_ALIGN.CENTER);tight(t);t.fill.solid();t.fill.fore_color.rgb=RGBColor.from_string('FFFFFF')
 if n==8:
  for i in (59,60,29,30,31):
   el=obj(i)._element;el.getparent().append(el)
  pos(30,12.49,10.04,1.72,.62)
  pos(29,11.02,9.67,1.24,.62)
 if n==17:
  for s in l.shapes:
   if s.has_chart:
    root=s.chart._chartSpace
    root.xpath('.//c:gapWidth')[0].set('val','27')
    mods[names[id(s.chart.part)]]=s.chart.part.blob
 if n in (9,11,12):resize(l._element)
 if n==11:
  for a in l._element.xpath(".//p:sp"):
   if int(a.xpath("./p:nvSpPr/p:cNvPr/@id")[0]) in (21,22,23,24,36,37):
    ext=a.xpath("./p:spPr/a:xfrm/a:ext")[0];off=a.xpath("./p:spPr/a:xfrm/a:off")[0]
    off.set("y",str(int(off.get("y"))-(I(.61)-int(ext.get("cy")))//2));ext.set("cy",str(I(.61)))
 mods[names[id(l.part)]]=l.part.blob
with ZipFile(src) as z,ZipFile('font28.pptx','w') as out:
 for f in z.infolist():out.writestr(f,mods.get(f.filename,z.read(f)))


