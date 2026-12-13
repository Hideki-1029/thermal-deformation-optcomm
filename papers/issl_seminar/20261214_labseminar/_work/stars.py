from build_effect_results import *
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor
original=Path('before_stars.pptx').read_bytes()
prs=Presentation(BytesIO(original))
original_names={id(p):str(p.partname).lstrip('/') for p in prs.part.package.iter_parts()}
ids=list(prs.slides._sldIdLst)
results=[]
mint='E5F5F0'
sky='E6F2FB'
def ct(v,x,y,w,sz=27,c=NAVY,b=False,h=.8):
 return text(p,v,x,y,w,h,sz,c,b,PP_ALIGN.CENTER)
def tx(v,x,y,w,sz=27,c=NAVY,b=False,h=.82):
 return text(p,v,x,y,w,h,sz,c,b)
def rect(x,y,w,h,bg=LIGHT,stroke=None):
 return box(p,x,y,w,h,bg,stroke,True)
def ln(x,y,X,Y,c=BLUE,t=3,a=False,d=False):
 return line(p,x,y,X,Y,c,t,a,d)
def finish(v,f,d,n,ch):
 conclusion(p,v)
 tx(f,1.1,14.11,22.6,19,GRAY,False,.55)
 notes(p,'目安　'+d+'\n'+n+'\n\n参照　docs/research_notes/stt_ccd_calibration/chapters/　'+ch)
def star(x,y,r,c):
 s=p.shapes.add_shape(MSO_SHAPE.STAR_5_POINT,I(x-r),I(y-r),I(2*r),I(2*r))
 s.fill.solid();s.fill.fore_color.rgb=RGBColor.from_string(c);s.line.fill.background()
p=frame(prs,'地上モデルと実機のずれを、捕捉前の星観測で測れるか？','軌道上校正の提案　｜　解析から実機へ',14)
strip(p,'前半の 2.78 µrad は、同じ解析モデルで条件を変えたときの残差。実機での精度はまだ分からない。','実機では、部材の剛性や取付状態、温度計の誤差によって、同じ温度から予測しても実際の指向とずれる可能性がある。')
tx('既知の星を、捕捉カメラ（CCD）で撮る',1.16,5,13.2,30,NAVY,True)
for i,(v,w,c) in enumerate([('星が写る位置を予測','STTの姿勢と星表、カメラの取付角を使う。',BLUE),('CCD画像から星の位置を測定','撮影時刻の温度と発熱状態も記録する。',TEAL),('位置の差を角度に換算','地上の予測に対するずれを、画像の2方向で求める。',ORANGE)]):
 y=6.24+i*2.08
 rect(1.2,y,.91,.89,c)
 ct(str(i+1),1.2,y+.12,.91,30,WHITE,True)
 tx(v,2.53,y,11.42,29,c,True)
 tx(w,2.53,y+.86,11.52,24,NAVY)
rect(14.64,5.08,10.78,7.18,NAVY)
ct('捕捉カメラの視野（模式図）',14.7,5.46,10.7,25,WHITE,True)
for x,y in [(15.7,6.75),(20.45,6.64),(23.67,8),(16.4,10.28),(21,11.54),(24.3,6.5),(19.7,9.99)]:star(x,y,.095,'A2BAD0')
ln(17.54,7.97,18.62,7.97,'74C7FF',4);ln(18.08,7.43,18.08,8.51,'74C7FF',4)
ct('予測位置',16,6.75,4.18,25,'86D4FF',True)
ln(18.55,8.18,21.76,9.82,'FFC174',4,True)
star(22.2,10.08,.46,'6EE6C4')
ct('観測位置',20.1,10.72,4.6,25,'6EE6C4',True)
tx('位置の差',20.36,8.13,3.95,25,'FFC174',True)
finish('星の方向を基準にすれば、相手衛星の軌道予測誤差を含めずに校正できる。','提案段階。捕捉カメラで星を検出できる条件や、位置を測る精度は今後検証する。','1分10秒','ここからは未検証の提案。前半では解析条件を変えたが、地上モデルと実機の差は検証できていない。そこで、通信相手を探す前に位置の分かっている星を見る。STTの姿勢と星表、公称の取付関係、地上の温度予測から計算した位置を十字で、実際に写った位置を星印で示す。時刻同期とカメラの内部標定を前提に、この差を角度に換算する。星一つから三軸姿勢を決める想定ではない。','03_system、04_formulation、05_stellar_feasibility')
p=frame(prs,'星で測れるのはSTTとCCDの相対角。送信光軸とのずれは残る','軌道上校正の提案　｜　観測できる範囲',15)
strip(p,'p.3 の取付基準に、捕捉カメラの光軸と送信光軸を加えて考える。','下の線は、各方法で比較する二つの基準を結ぶ。送信光軸の向きは、CCDに写る星だけでは決まらない。')
xx=[3.28,8.25,13.24,18.23,23.2]
for i,(x,v,c) in enumerate(zip(xx,['STTの光学基準','STTの取付基準','LCTの取付基準','CCDの光軸','送信光軸'],[TEAL,BLUE,BLUE,TEAL,ORANGE])):
 rect(x-2.17,5.24,4.34,1.02,c)
 ct(v,x-2.17,5.45,4.34,25,WHITE,True)
 ln(x,6.27,x,[9.5,7.45,7.45,11.56,11.56][i],BORDER,2,False,True)
for a,b,y,c,label in [(1,2,7.45,BLUE,'FEMで予測'),(0,3,9.5,TEAL,'星観測で測定'),(3,4,11.56,ORANGE,'校正後も残る差')]:
 x,X=xx[a],xx[b]
 ln(x,y,X,y,c,4)
 for u in [x,X]:ln(u,y-.23,u,y+.23,c,4)
 ct(label,x,y-.84,X-x,27,c,True)
tx('バスの変形による取付基準間の相対回転',14.32,7,11.2,26,BLUE,True)
ct('STT内部・衛星バス・CCD側の変動を合わせて観測する',3.26,9.81,15.05,25,TEAL)
tx('CCDと送信光軸が別々に動いた分は、別途評価する必要がある。',1.42,11.21,16.38,27,ORANGE,True)
finish('星観測からバスの熱変形だけを切り出すことはできない。校正の対象はSTT–CCD間のずれ。','各基準の関係を示す模式図。実際の光路や機器の並びとは異なる。','1分30秒','まず青は前半の解析と同じ、機械取付基準間の相対回転。緑は星で測る範囲で、STT内部やCCD側の変動も含む。この違いがあるので、星観測値をそのままバス変形の真値として扱わない。最後に橙。通信で向けたいのは送信光軸なので、CCDと送信光軸の差が変動すれば残る。光路や支持構造が決まった段階で別に見積もる。','03_system、04_formulation、06_error_budget')
p=frame(prs,'星観測を終えた後は、温度の変化から指向ずれを予測する','軌道上校正の提案　｜　星観測から初期捕捉まで',16)
for i,(t,v,c,bg) in enumerate([('① 地上で準備','温度から指向ずれを\n予測する式を用意',BLUE,sky),('② 星を観測','星の位置と温度から\n予測のずれを校正',TEAL,mint),('③ 通信方向へ旋回','姿勢が落ち着く間も\n温度を計測',NAVY,LIGHT),('④ 初期捕捉','最新の温度で予測し\n走査中心を補正',NAVY,LIGHT)]):
 x=1.1+6.27*i
 rect(x,3.54,5.58,3.24,bg)
 ct(t,x,4.03,5.58,27,c,True)
 ct(v,x,5.08,5.58,24,NAVY,False,1.38)
 if i<3:ln(x+5.64,5.12,x+6.2,5.12,GRAY,3,True)
ln(13.25,3.18,13.25,7.42,ORANGE,2,False,True)
ct('星観測はここまで',7.2,6.98,5.9,23,TEAL,True)
ct('以降は星を使わず、温度で予測',13.5,6.98,12,23,ORANGE,True)
tx('例　星観測で分かったずれだけを、地上モデルに足す場合',1.14,7.94,24,29,NAVY,True)
rect(1.1,8.9,24.4,1.55,LIGHT)
ct('捕捉時の予測値',1.3,9.35,5.34,31,NAVY,True)
ct('＝',6.53,9.35,1,31,NAVY,True)
ct('捕捉時の温度での地上予測',7.48,9.35,8.27,30,BLUE,True)
ct('＋',15.66,9.35,1,31,NAVY,True)
ct('星観測時の実測値と予測値の差',16.62,9.35,8.75,28,TEAL,True)
tx('姿勢を変えると日射条件も変わり得る。最後に測った角度を保持するだけでは、その後の熱変形を反映できない。',1.18,11.13,24.28,25,NAVY)
tx('先行例　Swarmでは星カメラの姿勢と温度を蓄積し、地上で温度モデルの係数を一括推定した。',1.18,12,24.28,23,GRAY)
finish('今回は、限られた星観測で校正し、観測終了後から捕捉までの予測精度を調べる。','Swarmの先行例　Herceg et al., Acta Astronautica 137 (2017), 205–213. DOI 10.1016/j.actaastro.2017.04.018','1分40秒','星を見る方向と相手の方向は異なる。指向を変えてからも熱変形が進む可能性がある。ここでは1軸の例で、星観測時の実測値から同じ時刻の地上予測を引いた差を残し、最新温度で計算した予測に加える。一定と仮定するのは予測のずれ。予測値そのものは温度で変わる。Swarmの先行例は長期データを用いた地上バッチ同定。短時間の更新や通信運用の実証とは区別する。','02_related_work、07_adaptation、08_operations')
p=frame(prs,'短い星観測で、補正量に加えて温度感度まで更新すべきか？','評価計画　｜　星観測を終えた後の予測を比較',17)
strip(p,'同じ温度履歴と指向変更を使い、観測終了後から初期捕捉までの指向誤差を4方式で比較する。','温度感度は、温度差が 1 K 変わったときに指向ずれがどれだけ変わるかを表す係数。')
rows=[['比較する方式','星から求めるもの','観測を終えた後の予測'],['① 地上モデルのみ','使わない','最新の温度を地上の式に入力'],['② 最後の観測値を保持','観測終了時の相対角','最後に測った角度をそのまま使う'],['③ 補正量を更新','実測値と地上予測の差','最新の温度での予測に補正量を足す'],['④ 温度感度も更新','補正量と、推定できる温度感度','更新した式に最新の温度を入力']]
for i,row in enumerate(rows):
 y=4.96+1.07*i
 rect(1.1,y,24.4,1.02,[NAVY,LIGHT,'F7FAFC',mint,sky][i])
 for j,t in enumerate(row):
  tx(t,[1.38,8.1,16.07][j],y+.22,[6.69,7.97,9.34][j],25,WHITE if i==0 else (TEAL if i==3 else BLUE if i==4 else NAVY),not j or not i)
for x,t,v,c in [(1.1,'温度差がほぼ変わらないとき','傾きは決めにくい。まず③で補正量を求める。',TEAL),(13.6,'複数の温度差が独立に変わるとき','④で、データから区別できる係数だけ更新する。',BLUE)]:
 tx(t,x+.12,10.87,11.94,27,c,True)
 tx(v,x+.12,11.77,12.05,23,NAVY)
finish('評価するのは、星を見ていない期間の指向誤差と、校正に使う時間を含めた捕捉までの時間。','未評価の計画。星の検出率・角度精度、姿勢変更後の温度変化、CCDと送信光軸の相対変動も考慮する。','1分40秒','①と③で星を使う効果、②と③で温度に追従する効果、③と④で感度まで更新する価値を調べる。温度が一定のまま何度測っても、ずれの大きさと温度に対する傾きは分けにくい。独立な温度変化や観測精度が十分な場合に、部分的に更新する。初めから全係数が推定できるとは置かない。校正時間を加えても捕捉が早まるかを確認する。','05_stellar_feasibility、07_adaptation、09_evaluation')
p=frame(prs,'温度で熱変形を予測し、実機とのずれを星観測で補う','まとめと議論',18)
for x,c,bg,t,head,items in [(1.1,BLUE,sky,'01　解析で確認したこと','温度による指向ずれの予測',[('対向面配置','内部リブとSTT取付面の温度を使い、\ny方向の残差の中央値は 2.78 µrad。'),('学習に使わなかった条件','同じ係数で、直射は 3.55 µrad、\n斜め入射は 3.37 µrad。'),('隣接面配置','温度の測点と係数を見直し、\n両軸で誤差を低減した。')]),(13.62,TEAL,mint,'02　これから検証すること','星観測による軌道上校正',[('星を観測できるか','捕捉カメラで星を検出できる条件と、\n相対角の測定精度を見積もる。'),('星観測の後も予測できるか','姿勢変更後の温度変化を含めて、\n4方式の指向誤差を比べる。'),('捕捉までの時間を短縮できるか','送信光軸に残るずれと、\n星観測にかかる時間を含めて評価する。')])]:
 rect(x,3.38,11.87,9.05,bg)
 tx(t,x+.48,3.85,11,24,c,True)
 tx(head,x+.48,4.62,11,33,NAVY,True)
 ln(x+.47,5.56,x+11.36,5.56,c,2)
 for i,(u,v) in enumerate(items):
  y=5.91+2.11*i
  tx(u,x+.48,y,11,26,c,True)
  tx(v,x+.48,y+.7,11,25,NAVY,False,1.36)
finish('議論したい点　短い星観測で、どんな温度変化があれば感度の更新まで進めるか？','対向面配置の数値は条件別RMSEの中央値。軌道上校正の効果は未検証。','1分','前半の解析と、今後行う実機との差の校正を区別して締める。対向面では直射30条件から1条件ずつ除外して評価。後半は補正量だけを更新する方法から始め、どの条件で感度まで求めるかを議論したい。','09_evaluation、10_roadmap。前半は12月13日研究ノート。')
lst=prs.slides._sldIdLst
add=list(lst)[-5:]
for e in list(lst):lst.remove(e)
for e in ids[:13]+add+ids[13:]:lst.append(e)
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
    candidate=HERE/'stars.pptx';candidate.write_bytes(output.getvalue())
    check=Presentation(candidate);old=Presentation(BytesIO(original))
    assert len(check.slides)==len(old.slides)+5
    for j in range(len(old.slides)):
        if True:
            k=j if j<13 else j+5
            assert etree.tostring(old.slides[j]._element)==etree.tostring(check.slides[k]._element),j
    with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
        modified={n for n in a.namelist() if a.read(n)!=b.read(n)}
        assert modified<=changed,modified-changed
        names=set(b.namelist())
        bad=[(n,r.get('Target')) for n in names if n.endswith('.rels') for r in etree.fromstring(b.read(n)) if r.get('TargetMode')!='External' and posixpath.normpath(posixpath.join(posixpath.dirname(posixpath.dirname(n)),r.get('Target'))).lstrip('/') not in names]
        assert not bad,bad

save()

