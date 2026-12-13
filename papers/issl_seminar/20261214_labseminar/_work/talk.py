from build_effect_results import *
from pptx.enum.shapes import MSO_SHAPE
original=Path('before_talk.pptx').read_bytes()
prs=Presentation(BytesIO(original))
original_names={id(p):str(p.partname).lstrip('/') for p in prs.part.package.iter_parts()}
ids=list(prs.slides._sldIdLst)
results=list(prs.slides)[4:11]
p5,p7,p8,p9,p11,p12,p13=results
p6=frame(prs,'外板間の温度差だけでは、内部や取付面の温度分布を区別できない','予測モデルの課題',6)
p10=frame(prs,'温度から予測した指向ずれを差し引くと、残差は 2.78 µrad','結果②　予測による指向誤差の低減',10)
def obj(p,i):return next(s for s in p.shapes if s.shape_id==i)
def edit(p,i,v):
 ts=obj(p,i)._element.xpath('.//a:t')
 ts[0].text=v
 for t in ts[1:]:t.text=''
def delete(p,seq):
 for i in seq:
  e=obj(p,i)._element;e.getparent().remove(e)
def pos(s,x,y,w,h):
 s.left=I(x);s.top=I(y);s.width=I(w);s.height=I(h)
def ct(p,v,x,y,w,h,sz,c=NAVY,b=False):
 return text(p,v,x,y,w,h,sz,c,b,PP_ALIGN.CENTER)
def memo(p,d,v,extra=None):
 old=p.notes_slide.notes_text_frame.text if extra==None else extra
 notes(p,'目安　'+d+'\n'+v+'\n\n補足・質疑用\n'+old)
def basic():
 import lxml.etree as E
 exec(Path('native_math.py').read_text('utf8-sig'.replace('utf8','utf-8')).split('def txt')[0],globals())
 global sh
 s=ct(p5,' ',1.65,3.52,9,1.14,35)
 sh={1:s._element}
 globals()['E']=E
 eq(1,52,lambda:expr('^θ =')+expr('a ΔT',orange)+expr('+ b'),'ctr')
delete(p5,[5,6,7,17,18,19,20,21,22,23,25])
edit(p5,3,'従来は、太陽が当たる面ごとに温度感度と切片を決めていた')
box(p5,1.1,3.25,24.4,1.55,LIGHT,None,True)
basic()
text(p5,'外板間の温度差に応じて変わる分と、一定のずれを足す',10.7,3.45,14.5,.6,29,NAVY,True)
text(p5,'a は温度差 1 K あたりの指向ずれ、b は温度差がゼロのときの指向ずれ',10.7,4.1,14.5,.58,23,GRAY)
edit(p5,9,'基本モデルの予測式　｜　s は太陽が当たる面')
edit(p5,13,'切片 b は、太陽面と機器の発熱状態で決まる')
for y,v,sz,c,b in [(5.35,'±Y面直射では y が支配軸',27,NAVY,True),(6.24,'＋Y面をPY、−Y面をMYと表す',25,NAVY,False),(7.13,'＋Y面に直射',25,ORANGE,True),(7.75,'温度差 ＝ PY面温度 − MY面温度',23,NAVY,False),(8.61,'−Y面に直射',25,ORANGE,True),(9.23,'温度差 ＝ MY面温度 − PY面温度',23,NAVY,False),(10.25,'太陽面を切り替えると、\n温度差の向きと係数が変わる',24,NAVY,True)]:
 text(p5,v,17.5,y,7.85,1.26 if y>10 else .72,sz,c,b)
text(p5,'ΔT は太陽面と反対面の中央温度の差。±X面直射では x が支配軸。g は y 成分で1、x 成分で0とする。',1.1,12.05,24.4,.69,22,GRAY)
text(p5,'太陽が当たる面が変わっても、同じ係数で指向ずれを予測できるだろうか？',1.42,13.17,23.76,.62,29,NAVY,True)
memo(p5,'1分','上の式から説明する。温度差が1 K変わると指向ずれが a だけ変わる。±Y面の例では、太陽面に応じて温度差の引き算と係数を切り替える。下の厳密な式は発熱をどう扱うか質問されたときに参照する。')
strip(p6,'例　両側の外板温度を同じにしたまま、内部リブとSTT取付面の温度だけが異なる場合を考える。','模式図の数値は説明用。青は外板の中央温度、紫と緑は今回追加する測点を示す。')
for i,(v,c,mid,t1,t2) in enumerate([('A　リブと取付面の測点がすべて25℃の例',PURPLE,25,25,25),('B　内部が高温で、取付面に温度差がある例',TEAL,28,27,23)]):
 x=1.1+i*12.55
 box(p6,x,4.94,11.85,7.53,WHITE,BORDER,True)
 text(p6,v,x+.4,5.27,11.25,.7,27,NAVY,True)
 ct(p6,'STT取付面',x+3.9,6.18,4,.55,23,GRAY,True)
 box(p6,x+2.05,6.91,7.76,3.79,LIGHT,BORDER)
 for dx,tc in [(1.85,20),(9.5,30)]:
  box(p6,x+dx,6.91,.52,3.79,BLUE,None)
  ct(p6,str(tc)+'°C',x+dx-.73,8.4,1.94,.68,24,WHITE,True) if False else None
  ct(p6,str(tc)+'°C',x+(0 if dx<3 else 10.02),8.46,1.83,.65,25,BLUE,True)
 for dx,tc in [(2.37,t1),(5.94,t2)]:
  box(p6,x+dx,6.91,3.57,.83,'DDF3EF',None)
  ct(p6,str(tc)+'°C',x+dx,7.04,3.57,.62,27,TEAL,True)
 box(p6,x+5.76,7.78,.34,2.91,PURPLE,None)
 ct(p6,'内部リブ',x+2.48,8.46,3.22,.68,24,PURPLE,True)
 ct(p6,str(mid)+'°C',x+6.16,8.46,3.2,.68,27,PURPLE,True)
 ct(p6,'−Y面',x+.65,10.84,2.9,.58,22,BLUE)
 ct(p6,'＋Y面',x+8.3,10.84,2.9,.58,22,BLUE)
 ct(p6,'外板間の温度差は 10 K',x,11.49,11.85,.73,30,BLUE,True)
conclusion(p6,'そこで、内部リブの温度とSTT取付面内の温度差も測り、予測に加える。')
text(p6,'衛星バスの断面を簡略化した図。機器の発熱状態は、従来の2機器から7機器に拡張する。',1.1,14.12,22,.54,20,GRAY)
memo(p6,'55秒','左右とも外板は20℃と30℃。外板だけを測ると区別できない。一方、右ではリブは中央の補間温度より3 K高く、取付面にも4 Kの差がある。この二つをどう式に入れるか、次のページで示す。','温度は説明用の仮定値。FEMの解析例ではない。図は中央にリブを配置した例。')
edit(p7,4,'7')
edit(p7,3,'今回の予測式では、内部リブとSTT取付面の温度情報を加える')
edit(p7,6,'内部構造・機器追加モデルの y 成分　｜　＋Y面と−Y面の直射で同じ係数を使う')
edit(p7,10,'前ページの例 B　｜　リブの温度偏差は 28 − 25 ＝ ＋3 K、取付面内の温度差は 23 − 27 ＝ −4 K')
edit(p7,42,'外板間の温度差の向きを固定し、太陽面ごとの切片を使わずに予測する。')
edit(p7,8,'外板間温度差　／　リブ温度偏差　／　取付面内温度差　／　機器の発熱状態')
memo(p7,'1分20秒','青が従来からの外板間温度差。常に＋Y面から−Y面を引く。紫は外板温度を直線で結んだ値からのずれ。緑はSTT取付面上の2点の差。例Bでは＋Y側の23℃から−Y側の27℃を引くので−4 K。灰色は7機器の発熱。構成と出力軸が同じなら、照射面が変わっても同じ係数を使う。')
edit(p8,4,'8')
edit(p8,3,'30条件の温度とFEM解析結果から、10個の係数をまとめて求める')
edit(p8,6,'＋Y面・−Y面に直射する30条件を使い、y 方向の指向ずれを予測する。')
edit(p8,7,'温度差と発熱状態から計算した予測値が、同じ時刻のFEM解析値に最も近くなるように係数を選ぶ。')
edit(p8,8,'① 各時刻の温度・発熱状態と指向ずれを組にする')
edit(p8,11,'X は入力10列、y は同じ時刻のFEM解析値を並べた列')
edit(p8,12,'② 予測誤差の二乗和が最小になる係数を求める')
edit(p8,69,'例えば外板間の温度差だけが 1 K 増えると、予測値は 25.65 µrad 減少する。')
memo(p8,'1分','右表の a を例に単位を説明する。他の係数は読み上げない。30条件をまとめたときの値が右表。精度評価では対象の条件を丸ごと外して再推定する。')
old9=p9.notes_slide.notes_text_frame.text
delete(p9,range(53,63))
edit(p9,47,'結果①　内部リブの温度偏差を加える効果')
edit(p9,48,'リブの温度偏差を加えると、外板感度 a はリブなしの値に近づく')
edit(p9,49,'9')
edit(p9,51,'リブの影響を調べるため、同じ4条件で構造と温度入力を変え、外板感度 a を比較した。')
edit(p9,52,'前ページの30条件とは別の比較。ここでは取付面の温度差を使わず、共通の切片を置いた。')
for i in range(63,80):
 s=obj(p9,i);s.top-=I(3.86)
edit(p9,68,'① リブなし（隔壁あり）')
edit(p9,72,'② リブ・機器追加')
edit(p9,76,'③ リブ・機器追加')
text(p9,'リブなしの外板感度（−30.35 µrad/K）との差',1.25,8.82,23,.75,29,NAVY,True)
for i,(v,num,c) in enumerate([('② 外板間の温度差のみ',1.94,BLUE),('③ リブ温度偏差も追加',1.32,PURPLE)]):
 y=9.94+i*1.26
 text(p9,v,1.4,y,6.7,.75,27,c,True)
 box(p9,8.4,y,6.14*num,.68,c,None)
 text(p9,f'{num:.2f} µrad/K',8.65+6.14*num,y,4.4,.76,29,c,True)
edit(p9,81,'リブの温度偏差を別の項で表すと、外板感度の差は 1.94 から 1.32 µrad/K に縮まった。')
edit(p9,82,'リブなしの値との差は残る。係数の比較だけでは、リブの物理的な寄与を完全に分離できたとはいえない。')
memo(p9,'1分','ここだけはリブの効果を見るための4条件の比較。表の①を基準に、②と③の差を下の棒で比べる。リブの温度を別の項にすると、外板感度はリブなしに近づくが一致はしない。',old9.split('\n',1)[1])
strip(p10,'内部構造・機器追加モデルの y 成分　｜　＋Y面・−Y面に直射する30条件で評価','29条件で係数を求め、残り1条件を予測する。これを30回繰り返し、各条件で計算した誤差の中央値を比べる。')
for i,(title,val,desc,c) in enumerate([('補正なし','1,130.86','FEMの指向ずれのRMS',GRAY),('外板・リブ・機器発熱で予測','9.60','取付面の温度差を使わない場合',PURPLE),('STT取付面の温度差も追加','2.78','今回の予測式を使った場合',TEAL)]):
 x=1.1+8.45*i
 box(p10,x,5.41,7.5,4.96,LIGHT,None,True)
 ct(p10,title,x,5.98,7.5,.79,26,c,True)
 ct(p10,val,x,7.02,7.5,1.17,62,c,True)
 ct(p10,'µrad',x,8.28,7.5,.68,30,c)
 ct(p10,desc,x,9.37,7.5,.73,22,NAVY)
 if i<2:line(p10,x+7.6,7.78,x+8.35,7.78,BLUE,3,True)
ct(p10,'補正後の誤差は、FEMの指向ずれから予測値を差し引いた残差の二乗平均平方根（RMSE）。',1.1,11.26,24.4,.79,26,NAVY)
conclusion(p10,'STT取付面の温度差を加えると、残差の中央値は 9.60 から 2.78 µrad に下がった。')
text(p10,'温度から予測する2通りの式は、いずれも切片をゼロに固定。熱変形以外の指向誤差は含まない。',1.1,14.12,22,.51,20,GRAY)
memo(p10,'55秒','ここからは30条件の結果。予測しないと約1131 µrad。外板とリブ、発熱で補正すると9.60 µrad。さらにSTT取付面の温度差で2.78 µradまで下がる。次は30条件とは別の軌道や照射方向でも使えるかを見る。',old9.split('\n')[0]+'\n12月13日研究ノート「反対面配置で分かったこと」の追加なしとPZ面内を比較。')
edit(p11,2,'結果③　学習に使わなかった条件での予測')
edit(p11,3,'係数を固定しても、別の直射条件で 3.55 µrad、斜め入射で 3.37 µrad')
edit(p11,4,'11')
edit(p11,20,'直射30条件で決めた係数をそのまま使い、斜め入射でも残差を数 µrad に抑えた。')
memo(p11,'50秒','今度は30条件すべてで係数を決め、別の18条件に適用した。右の2つの残差を紹介する。斜めは1方向だけなので、任意の方向で使えるかは今後の課題。')
edit(p12,2,'結果④　STTを隣接面に移した場合')
edit(p12,3,'STTを隣接面に移した場合も、係数を求め直すと両軸の残差が小さくなった')
edit(p12,4,'12')
edit(p12,21,'隣接面配置では、外板と両取付面の温度差を使い、y 方向の誤差を 89.15 から 2.63 µrad に低減した。')
memo(p12,'50秒','前ページとの違いは、衛星構成そのものが変わった点。入力を選び直し、13条件で係数を求め直した。4条件の平均で、特にy方向の低減が大きい。')
edit(p13,4,'13')
edit(p13,3,'温度計は何点必要か？　同じ点数でも測る位置によって誤差が変わる')
memo(p13,'1分','ここは典型値ではなく条件ごとのRMSEの最大値を見る。左の7点同士を比べると、どの向きの温度差を測るかで効果が変わる。左では9点、右では6点で両軸が目安を満たした。地上の解析と実機に差がある場合、軌道上でどう校正するかが次の課題。')
lst=prs.slides._sldIdLst
add=list(lst)[-2:]
for e in list(lst):lst.remove(e)
for e in ids[:5]+add[:1]+ids[5:8]+add[1:]+ids[8:]:lst.append(e)
def save():
    changed={'ppt/presentation.xml','ppt/_rels/presentation.xml.rels','[Content_Types].xml'}
    for sl in results:
        for part in (sl.part,sl.notes_slide.part):
            name=original_names[id(part)]
            changed.add(name)
            pp=Path(name)
            changed.add(str(pp.parent/'_rels'/(pp.name+'.rels')).replace('\\','/'))
    with ZipFile(BytesIO(original)) as z: occupied=set(z.namelist())
    allparts=list(prs.part.package.iter_parts())
    for part in allparts:
        if id(part) in original_names: part._partname=PackURI('/'+original_names[id(part)])
    for part in allparts:
        if id(part) not in original_names:
            name=str(part.partname).lstrip('/')
            if name in occupied:
                prefix,_,suffix=re.match(r'(.*?)(\d+)(\.[^/.]+)$',name).groups()
                n=1
                while f'{prefix}{n}{suffix}' in occupied: n+=1
                name=f'{prefix}{n}{suffix}'
            part._partname=PackURI('/'+name);occupied.add(name)
    buf=BytesIO();prs.save(buf);buf.seek(0)
    output=BytesIO()
    with ZipFile(BytesIO(original)) as source,ZipFile(buf) as generated:
        added=set(generated.namelist())-set(source.namelist())
        ct=etree.fromstring(source.read('[Content_Types].xml'))
        newct=etree.fromstring(generated.read('[Content_Types].xml'))
        keys={(e.tag,e.get('Extension') or e.get('PartName')) for e in ct}
        for e in newct:
            key=e.tag,e.get('Extension') or e.get('PartName')
            if key not in keys: ct.append(deepcopy(e));keys.add(key)
        ctbytes=etree.tostring(ct,encoding='UTF-8',xml_declaration=True,standalone=True)
        with ZipFile(output,'w',ZIP_DEFLATED) as out:
            for entry in source.infolist():
                blob=ctbytes if entry.filename=='[Content_Types].xml' else generated.read(entry.filename) if entry.filename in changed and entry.filename in generated.namelist() else source.read(entry.filename)
                out.writestr(entry,blob)
            for name in sorted(added): out.writestr(name,generated.read(name))
    candidate=HERE/'talk.pptx';candidate.write_bytes(output.getvalue())
    check=Presentation(candidate);old=Presentation(BytesIO(original))
    assert len(check.slides)==len(old.slides)+2
    for j in range(len(old.slides)):
        if j not in range(4,11):
            k=j if j<4 else j+2
            assert etree.tostring(old.slides[j]._element)==etree.tostring(check.slides[k]._element),j
    with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
        modified={n for n in a.namelist() if a.read(n)!=b.read(n)}
        assert modified<=changed,modified-changed
        names=set(b.namelist())
        bad=[(n,r.get('Target')) for n in names if n.endswith('.rels') for r in etree.fromstring(b.read(n)) if r.get('TargetMode')!='External' and posixpath.normpath(posixpath.join(posixpath.dirname(posixpath.dirname(n)),r.get('Target'))).lstrip('/') not in names]
        assert not bad,bad

save()

