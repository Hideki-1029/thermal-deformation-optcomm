from pptx import Presentation
from pptx.util import Inches as I,Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
from zipfile import ZipFile
from build_first4 import text,BLUE,GRAY,ORANGE,NAVY
from pathlib import Path
source='before_intro_update.pptx'
p=Presentation(source)
names={id(s):str(s.partname)[1:] for s in p.part.package.iter_parts()}
mods={}
def shape(i):return next(s for s in l.shapes if s.shape_id==i)
def pos(s,x,y,w,h):
 s.left=I(x);s.top=I(y);s.width=I(w);s.height=I(h)
def change(i,v,x,y,w,h,sz,c=NAVY,b=False,align=PP_ALIGN.LEFT):
 s=shape(i);pos(s,x,y,w,h);tf=s.text_frame;tf.clear()
 for j,t in enumerate(v.split('|')):
  a=tf.add_paragraph() if j else tf.paragraphs[0]
  a.alignment=align;a.space_before=Pt(0);a.space_after=Pt(6);a.line_spacing=1.1
  r=a.add_run();r.text=t;r.font.size=Pt(sz);r.font.name='Meiryo';r.font.bold=b;r.font.color.rgb=RGBColor.from_string(c)
 s.name=v[:65]
C=PP_ALIGN.CENTER
for n,l in enumerate(list(p.slides)[:23],1):
 if n in [1,2,7,18]:continue
 change(49 if n==13 else 4,f'{n} / 23',23.25,13.89,2.65,.6,22,GRAY,False,PP_ALIGN.RIGHT)
 if n==3:
  for t in l._element.xpath('.//a:t'):
   if 'urad' in t.text:t.text=t.text.replace('urad',' µrad')
 if n==5:
  change(2,'はじめに　｜　① 構成・条件への拡張',.6,.33,20,.5,20,BLUE,True)
  change(3,'衛星の内部構造や機器配置を変えて、熱変形予測の適用範囲を検証する',1.61,1.92,24,1,34,NAVY,True)
  change(5,'共通の構成定義から熱モデルと構造モデルを生成',1.1,3.26,15.6,.75,28,BLUE,True)
  change(17,'変更する構成',1.1,7.21,13,.7,28,NAVY,True)
  change(18,'STTとLCTの相対配置　／　内部パネル　／　内部機器',1.1,8.01,14.9,.75,25)
  shape(19).top=I(8.9)
  change(20,'今回の検証内容',1.1,9.24,13,.7,28,BLUE,True)
  change(21,'・STTの配置を変えても予測できるか？|・内部リブの温度を加えると予測精度は上がるか？|・温度計はどこに何点必要か？',1.1,10.05,15.4,2.28,25)
  change(22,'内部構造・機器追加モデル',15.94,2.92,9.3,.7,28,NAVY,True,C)
  change(25,'内部パネルと機器を追加したFEMモデル',15.88,12.76,9.46,.8,21,GRAY,False,C)
  pos(shape(26),1.1,12.55,14.55,1)
  change(27,'衛星構成に応じて、予測に使う温度と係数を見直す。',1.27,12.77,14.22,.75,24,BLUE,True)
 if n==6:
  change(2,'はじめに　｜　② 実機との差の補正',.6,.33,20,.5,20,ORANGE,True)
  change(3,'地上モデルと実機のずれを、捕捉カメラによる星観測で補う',1.61,1.92,24,1,34,NAVY,True)
  change(5,'想定構成　STTとLCTは対向面、捕捉カメラ（CCD）はLCTの隣',1.06,3.15,14.1,.8,23,NAVY,True)
  change(18,'送信光軸',3.42,11.68,2.75,.72,24,ORANGE,False,PP_ALIGN.RIGHT)
  change(19,'CCD光軸',8.27,11.34,3.5,.7,24,BLUE)
  change(23,'星観測で|STTとCCDの|相対角を推定',10.6,6.36,3.62,2.29,23,BLUE,True,C)
  change(26,'公称の取付角を差し引いた後のずれ',15.45,3.53,9.9,.7,25,NAVY,True)
  change(32,'STT光学基準',15.22,7.25,2.44,.6,17,GRAY,False,C)
  change(33,'CCD光軸',17.57,7.25,1.85,.6,17,BLUE,False,C)
  change(34,'送信光軸',18.43,6.54,1.91,.65,17,ORANGE,False,C)
  change(35,'星で測れる角度差|STT光学基準とCCD光軸',19.8,4.46,5.65,1.3,22,BLUE,True)
  change(36,'別途評価する角度差|CCD光軸と送信光軸',19.97,6.11,5.48,1.38,22,ORANGE,True)
  change(37,'星観測で校正 → 通信方向へ指向変更',15.2,8.38,10.72,.75,26,ORANGE,True)
  change(38,'星観測を終えた後は、温度から指向ずれを予測する。',15.2,9.22,10.7,.95,21,NAVY)
  change(40,'今回検討すること',15.2,10.52,10.3,.7,27,ORANGE,True)
  change(41,'・捕捉カメラで何を観測できるか？|・限られた星観測で何を更新するか？|・観測後の予測精度をどう評価するか？',15.2,11.38,10.6,2.41,24)
 mods[names[id(l.part)]]=l.part.blob
with ZipFile(source) as z,ZipFile('intro_update.pptx','w') as out:
 for f in z.infolist():out.writestr(f,mods.get(f.filename,z.read(f)))
with ZipFile(source) as z,ZipFile('intro_update.pptx') as out:
 assert out.testzip()==None
 assert {f for f in z.namelist() if z.read(f)!=out.read(f)}==set(mods)
print(len(mods))
