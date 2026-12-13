from build_effect_results import *
original=Path('before_rib_accuracy.pptx').read_bytes()
prs=Presentation(BytesIO(original))
original_names={id(p):str(p.partname).lstrip('/') for p in prs.part.package.iter_parts()}
l=prs.slides[12];results=[l]
old=l.notes_slide.notes_text_frame.text.split('補足・質疑用')[-1]
for s in list(l.shapes):
 if s.shape_id in (47,48,49):continue
 e=s._element;e.getparent().remove(e)
for i,t in [(47,'結果①　内部リブの温度偏差を加える効果'),(48,'結果1：内部リブの温度偏差を加えると、未学習の8条件すべてで予測誤差が減少')]:
 s=next(s for s in l.shapes if s.shape_id==i)
 for j,r in enumerate(s._element.xpath('.//a:t')):r.text=t if j==0 else ''
 s.name=t
data=pd.read_csv(RESULTS/'internal_zy_c1_rib_validation/holdout_metrics.csv')
d=data[data['mode']=='absolute'].pivot(index='case',columns='model',values='rmse_urad').loc[[10,25,11,12,16,18,19,26],['dy','dy_rib']]
assert len(d)==8 and (d.dy>d.dy_rib).all()
a,b=d.median()
print(a,b)
box(l,1.1,3.3,24.4,1.24,LIGHT,None,True)
text(l,'同じ衛星構成で、外板間の温度差だけを使う場合と、内部リブの温度偏差も使う場合を比較した。',1.39,3.38,23.95,.71,28,NAVY,True)
text(l,'両式とも同じ4条件で係数を決め、残る8条件では係数を固定。各式で全条件に共通の切片を使い、取付面の温度差は含めない。',1.39,4.05,23.95,.47,21,GRAY)
text(l,'y 方向の予測誤差（RMSE）[µrad]',1.1,4.88,12,.76,29,NAVY,True)
cats=['軌道変更\nHOT','軌道変更\nSentinel-1','表面被覆\n黒色','表面被覆\nアロジン','発熱変更\n両方OFF','発熱変更\nPCDU OFF','発熱変更\nPROP OFF','斜め入射\n＋X・＋Y']
ch=chart(l,1.04,5.48,24.55,6.55,cats,[('外板間温度差のみ',d.dy),('外板間温度差 ＋ リブ温度偏差',d.dy_rib)],120,30,colors=('9AAEBF',PURPLE),labels=True,labelsize=28,ticksize=28)
ch.font.size=ch.legend.font.size=ch.value_axis.tick_labels.font.size=Pt(28)
ch.plots[0].gap_width=48
box(l,1.1,12.39,24.4,1.31,LIGHT,None,True)
text(l,'8条件のRMSE中央値',2.2,12.73,7.69,.83,32,NAVY,True)
text(l,f'{a:.2f} µrad',10.17,12.57,5.41,1.08,45,NAVY,True)
line(l,15.03,13.06,16.59,13.06,PURPLE,4,True)
text(l,f'{b:.2f} µrad',17.52,12.57,6.42,1.08,45,PURPLE,True)
text(l,'PCDUは電源制御器、PROPは推進系。前後のページとは学習条件と切片の扱いが異なるため、誤差の比較はこのページ内で行う。',1.1,14.04,22,.61,20,GRAY)
notes(l,'目安　45秒\n内部リブのある同じ構造で、リブ温度を予測に使う効果を調べました。灰色は外板だけ、紫はリブ中央の温度をもう1点使った結果です。軌道や被覆、機器の発熱、照射方向を変えた8条件すべてで紫が低くなりました。次は取付面の温度差の効果を別の条件で確認します。\n\n学習は04、05、08、09。評価は左から10、25、11、12、16、18、19、26。各条件で全時刻のRMSEを求め、8値の中央値を比較。\n出典　results/femap_deformation/comparisons/internal_zy_c1_rib_validation/holdout_metrics.csv の absolute、dy と dy_rib。\n\n補足・質疑用'+old)
def save():
    changed={'[Content_Types].xml'}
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
    candidate=HERE/'rib_accuracy.pptx';candidate.write_bytes(output.getvalue())
    check=Presentation(candidate);old=Presentation(BytesIO(original))
    assert len(check.slides)==len(old.slides)
    for j in range(len(old.slides)):
        if j!=12:
            k=j
            assert etree.tostring(old.slides[j]._element)==etree.tostring(check.slides[k]._element),j
    with ZipFile(BytesIO(original)) as a,ZipFile(candidate) as b:
        modified={n for n in a.namelist() if a.read(n)!=b.read(n)}
        assert modified<=changed,modified-changed
        names=set(b.namelist())
        bad=[(n,r.get('Target')) for n in names if n.endswith('.rels') for r in etree.fromstring(b.read(n)) if r.get('TargetMode')!='External' and posixpath.normpath(posixpath.join(posixpath.dirname(posixpath.dirname(n)),r.get('Target'))).lstrip('/') not in names]
        assert not bad,bad

save()
