from build_effect_results import *
from pptx.chart.data import CategoryChartData
from pptx.enum.text import MSO_ANCHOR
from pptx.dml.color import RGBColor
from zipfile import ZIP_DEFLATED
src='before_rib_table.pptx'
prs=Presentation(src)
names={id(s):str(s.partname)[1:] for s in prs.part.package.iter_parts()}
l=prs.slides[12]
def obj(i):return next(s for s in l.shapes if s.shape_id==i)
def edit(i,v):
 s=obj(i)
 for j,t in enumerate(s._element.xpath('.//a:t')):t.text=v if j==0 else ''
 s.name=v[:62]
edit(48,'結果1：リブ温度を加えると、外板感度 a はほぼ変わらず、予測誤差が減少')
edit(51,'リブと機器を追加した同じ構造で、外板間の温度差のみを使う式②と、リブの温度偏差も使う式③を比較。')
edit(52,'同じ4条件で各式の係数と共通切片を求め、未学習の8条件では固定。取付面の温度差は含めない。')
edit(53,'y 方向のRMSE [µrad]　｜　8条件のうち代表4例')
obj(53).width=I(13.9)
s=obj(54);s.width=I(13.22)
ch=s.chart
d=pd.read_csv(RESULTS/'internal_zy_c1_rib_validation/holdout_metrics.csv')
d=d[d['mode']=='absolute'].pivot(index='case',columns='model',values='rmse_urad')[['dy','dy_rib']]
assert len(d)==8 and (d.dy>d.dy_rib).all()
data=CategoryChartData()
data.categories=['軌道変更\nHOT','表面被覆\n黒色','発熱変更\n両方OFF','斜め入射\n＋X・＋Y']
for name,key in [('② 外板のみ','dy'),('③ リブ温度を追加','dy_rib')]:
 data.add_series(name,d.loc[[10,11,16,26],key].tolist())
ch.replace_data(data)
ch.plots[0].gap_width=48
line(l,14.66,4.95,14.66,11.91,BORDER,2)
text(l,'外板感度 a とリブ温度偏差の係数 c',15.03,4.88,10.7,.76,29,NAVY,True)
text(l,'単位はともに µrad/K。①は比較用のリブなしモデル。',15.05,5.67,10.62,.62,22,GRAY)
rows=[['構造','温度入力','a','c'],['① リブなし','外板のみ','−30.35','—'],['② リブ・機器追加','外板のみ','−28.41','—'],['③ リブ・機器追加','外板＋リブ','−29.03','−11.25']]
table=l.shapes.add_table(4,4,I(15.05),I(6.42),I(10.52),I(4.16)).table
for col,w in zip(table.columns,[3.83,2.65,2.02,2.02]):col.width=I(w)
for i,rr in enumerate(rows):
 for j,v in enumerate(rr):
  c=table.cell(i,j);c.text=v;c.fill.solid();c.fill.fore_color.rgb=RGBColor.from_string([NAVY,'F3F7FA','E5EDF3','F1EAF9'][i])
  c.margin_left=c.margin_right=I(.035);c.margin_top=c.margin_bottom=I(.02);c.vertical_anchor=MSO_ANCHOR.MIDDLE
  pp=c.text_frame.paragraphs[0];pp.alignment=PP_ALIGN.CENTER;pp.space_before=pp.space_after=Pt(0)
  r=pp.runs[0];r.font.name='Meiryo';r.font.size=Pt(28);r.font.bold=i in (0,3) or j==2
  r.font.color.rgb=RGBColor.from_string(WHITE if not i else '75499D' if i==3 else NAVY)
text(l,'②と③で、a の差は 0.62 µrad/K。',15.08,11.04,10.6,.92,31,PURPLE,True)
edit(56,'全8条件で改善（RMSE中央値）')
obj(56).left=I(1.43);obj(56).width=I(8.65)
edit(60,'「両方OFF」は電源制御器と推進系の発熱を停止した条件。前後のページとは学習条件と切片の扱いが異なる。')
tf=l.notes_slide.notes_text_frame
tf.text=tf.text.replace('灰色は外板だけ、紫はリブ中央の温度をもう1点使った結果です。','表の①は隔壁あり、Yリブなし。②と③は同じ構造です。リブの温度偏差を追加して係数を求め直しても、外板感度は約−29 µrad/Kでほぼ同じでした。灰色は②、紫は③です。').replace('評価は左から10、25、11、12、16、18、19、26。','グラフは左から10、11、16、26。ほかに25、12、18、19を含む8条件で集計。')+'\n各条件のRMSE [µrad]（② → ③）\n'+'\n'.join(f'Case {i}　{v.dy:.2f} → {v.dy_rib:.2f}' for i,v in d.iterrows())
parts=[l.part,l.notes_slide.part,ch.part,ch.part.chart_workbook.xlsx_part]
mods={names[id(a)]:a.blob for a in parts}
with ZipFile(src) as z,ZipFile('rib_table.pptx','w') as out:
 for f in z.infolist():out.writestr(f,mods.get(f.filename,z.read(f)))
print(mods.keys())
