from build_effect_results import *
from pptx.chart.data import CategoryChartData
from pptx.enum.chart import XL_AXIS_CROSSES
from pptx.dml.color import RGBColor
src='before_story.pptx'
p=Presentation(src)
names={id(s):str(s.partname)[1:] for s in p.part.package.iter_parts()}
rib,main,mount,adj,sensor=list(p.slides)[12:17]
d=p.slides._sldIdLst;d.insert(12,d[13])
mods={'ppt/presentation.xml':p.part.blob}
def obj(i):return next(s for s in l.shapes if s.shape_id==i)
def edit(i,t):
 s=obj(i)
 for j,r in enumerate(s._element.xpath('.//a:t')):r.text=t if j==0 else ''
 s.name=t[:70]
def delete(*ids):
 for i in ids:
  a=obj(i)._element;a.getparent().remove(a)
def label(v,x,y,w,h=.75,sz=28,c=NAVY,b=True,center=False):
 t=text(l,v,x,y,w,h,sz,c,b,PP_ALIGN.CENTER if center else PP_ALIGN.LEFT)
 for pp in t.text_frame.paragraphs:pp.line_spacing=1.;pp.space_after=Pt(2)
 return t
def extra(sl):return sl.notes_slide.notes_text_frame.text.split('補足・質疑用')[-1].strip()
def finish(t,ex=None):
 notes(l,t+'\n\n補足・質疑用\n'+(extra(l) if ex==None else ex))
 for a in [l.part,l.notes_slide.part]:mods[names[id(a)]]=a.blob
def header(idx,theme,title):
 edit(2,'結果'+idx+'　｜　'+theme);edit(3,title)
l=main
header('①','対向面配置での補正効果','温度で補正すると、直射・斜め入射ともに y 方向の残差の中央値は 4 µrad 未満')
edit(4,'13 / 23')
edit(6,'内部構造・機器追加モデルの y 方向で、補正前と今回の予測式で補正した後の誤差を比較した。')
edit(7,'外板・内部リブ・STT取付面の温度と機器の発熱状態を使い、FEMの指向ずれから予測値を差し引く。')
delete(*range(8,26))
for x,w,v in [(1.44,6.2,'評価条件'),(7.98,6.7,'係数の決め方'),(14.47,4.91,'補正前のRMS [µrad]'),(20.17,5.14,'補正後のRMSE [µrad]')]:
 label(v,x,5.08,w,.72,28,NAVY,True,x>14)
for j,(v,sub,fit,before,after) in enumerate([
 ('直射 30条件','＋Y面・−Y面への直射','29条件で同定し、\n残りの1条件を予測','1,130.86','2.78'),
 ('未学習の直射 8条件','軌道・表面被覆・発熱を変更','直射30条件で同定し、\n係数を固定','173.64','3.55'),
 ('未学習の斜め入射 10条件','＋X面と＋Y面の間の1方向','直射30条件で同定し、\n係数を固定','1,145.80','3.37')]):
 y=5.91+j*2.07
 box(l,1.1,y,24.4,1.91,LIGHT if j!=1 else 'F7FAFC',None,True)
 label(v,1.43,y+.33,6.66,.74,29)
 label(sub,1.43,y+1.13,6.55,.6,22,GRAY,False)
 label(fit,8.02,y+.41,6.18,1.43,28,NAVY,False)
 label(before,14.42,y+.49,4.96,1.08,45,NAVY,True,True)
 line(l,19.32,y+.94,20.41,y+.94,TEAL,4,True)
 label(after,20.57,y+.43,4.36,1.22,50,TEAL,True,True)
label('各条件の時系列から補正前の指向ずれと補正後の残差の二乗平均平方根を求め、各行にその中央値を示す。',1.25,12.12,23,.62,22,GRAY,False)
edit(27,'直射で求めた係数を調整せずに使っても、未学習条件の残差の中央値は直射で 3.55 µrad、斜め入射で 3.37 µrad。')
edit(28,'評価対象は熱変形による指向ずれのみ。斜め入射は1方向で発熱条件を変えた。')
finish('目安　55秒\nまず予測式全体の効果です。直射30条件を一つずつ外すと、補正前の約1131 µradが2.78 µradになりました。下の2行は30条件で係数を決めてから固定し、別の条件に適用した結果です。直射も斜め入射も残差の中央値は4 µrad未満です。次の2枚ではリブと取付面の温度を測る意味を個別に見ます。',extra(l).split('12月13日')[0].replace('sameケース集合','同じ条件群')+extra(mount).split('グラフは')[0])
l=rib
edit(47,'結果②　｜　内部リブの温度を測る効果')
edit(48,'リブ温度を加えると、外板感度 a はほぼ変わらず、未学習8条件すべてで誤差が減少')
edit(49,'14 / 23')
edit(51,'リブの効果を調べるため、同じ構造で外板間の温度差だけを使う式②と、リブの温度偏差も使う式③を比較した。')
edit(52,'この比較だけは別の4条件で各式の係数と共通切片を求め、取付面の温度差は使わない。評価する8条件は前ページの直射8条件とは異なる。')
delete(65)
label('外板感度 a の差は 0.62 µrad/K。\nリブの温度偏差を別の項で表せた。',15.08,10.84,10.7,1.42,28,PURPLE)
finish(l.notes_slide.notes_text_frame.text.split('補足・質疑用')[0].strip().replace('内部リブのある同じ構造で','前ページと学習条件が違うので、ここでは灰色と紫だけを比較します。内部リブのある同じ構造で'))
l=mount
header('③','STT取付面の温度差を測る効果','STT取付面の温度差を加えると、直射・斜め入射ともにRMSEの中央値が半分以下に低下')
edit(6,'p.13 と同じ3組の条件で、STT取付面内の温度差を予測に使う場合と使わない場合を比較した。')
edit(7,'外板間の温度差・内部リブの温度偏差・機器の発熱状態は両式に共通。切片をゼロに固定し、係数は式ごとに求め直す。')
edit(8,'y 方向の予測誤差（RMSE）の中央値 [µrad]')
ch=obj(9).chart
data=CategoryChartData();data.categories=['直射30条件\n1条件ずつ除外','未学習の直射\n8条件','未学習の斜め入射\n10条件']
data.add_series('取付面内温度差なし',[9.60,11.49,7.82]);data.add_series('取付面内温度差あり',[2.78,3.55,3.37])
ch.replace_data(data)
ch._chartSpace.xpath('.//c:valAx/c:scaling/c:logBase')[0].getparent().remove(ch._chartSpace.xpath('.//c:valAx/c:scaling/c:logBase')[0])
va=ch.value_axis;va.minimum_scale=0;va.maximum_scale=14;va.major_unit=2
ch.plots[0].gap_width=55
for a in [ch.part,ch.part.chart_workbook.xlsx_part]:mods[names[id(a)]]=a.blob
delete(11,12,13,14,15,16,17,18)
label('直射30条件での比較',17.66,5.53,7.65,.8,30)
label('9.60 → 2.78 µrad',17.66,6.48,7.75,.98,39,TEAL)
line(l,17.66,7.93,25.09,7.93,BORDER,2)
label('未学習の斜め入射でも',17.66,8.55,7.69,.8,30)
label('10条件すべてで改善',17.66,9.53,7.71,.88,33,TEAL)
label('最大RMSEも低下\n8.31 → 3.85 µrad',17.66,10.74,7.7,1.42,28,NAVY,False)
edit(20,'外板とリブの温度を測った上で、STT取付面の2点を追加すると、未学習条件でも予測精度が上がった。')
edit(21,'対向面配置の y 方向を評価。未学習の2組には各式を直射30条件で同定して適用。斜め入射は1方向。')
finish('目安　50秒\np.13の評価条件に戻ります。緑がp.13の補正後の値です。今回は灰色の式も温度で予測しています。違いは取付面の温度差を入力するかどうかです。3組とも残差の中央値は半分以下で、斜め入射では10条件すべてで改善しました。次に、STTの配置自体を変えます。','出典　12月13日研究ノート「反対面配置で分かったこと」「PX・PY斜め入射10ケースでの評価」。基準切片は両式ともゼロ。最大RMSEは斜め入射10条件のうち最大のケース別RMSE。')
l=adj
header('④','STTを隣接面に移した場合','隣接面配置で係数を求め直すと、未学習4条件の平均RMSEは両軸とも 3 µrad 未満')
edit(6,'STTをLCTの隣接面に移し、外板・両取付面の温度差と2機器の発熱状態から x・y 両方向を予測した。')
edit(7,'隣接面配置の13条件で係数を求め、軌道・被覆が異なる4条件を予測。各条件で求めた補正前のRMSと補正後のRMSEを平均した。')
edit(9,'補正前 → 補正後（4条件平均）')
edit(16,'隣接面配置の13条件で同定')
edit(21,'隣接面配置でも、温度から予測した指向ずれを差し引くと、x・y 両方向で誤差が小さくなった。')
finish(l.notes_slide.notes_text_frame.text.split('補足・質疑用')[0].strip())
l=sensor
header('⑤','温度計の点数と配置','対向面配置では9点、隣接面配置では6点で、両軸の最大RMSEを 10 µrad 以下に抑えられた')
edit(6,'左図の7点の例では、STT取付面で x 方向の温度差を測ると x 軸、y 方向を測ると y 軸の誤差が小さくなる。')
edit(7,'縦軸は条件別RMSEの最大値。測点配置ごとに係数を求め直した。破線の10 µradは比較の目安。')
edit(8,'対向面配置（内部構造・機器追加モデル）')
edit(15,'計9点　外板・リブ5点 ＋ 片側の取付面4点')
edit(17,'計6点　各外板の中央1点')
edit(18,'両配置で評価条件は異なる。ここで示したのは10 µrad以下を達成した配置例であり、必要最小点数や瞬時誤差の上限は未確認。')
finish(l.notes_slide.notes_text_frame.text.split('補足・質疑用')[0].strip())
with ZipFile(src) as z,ZipFile('story.pptx','w') as out:
 for f in z.infolist():out.writestr(f,mods.get(f.filename,z.read(f)))
print(mods.keys())
