import pandas as pd, numpy as np, openpyxl, json, sys
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.styles import Font, PatternFill, Alignment
src='data/sa_keu_audit.csv'  # run from the repository root on the table at commit 34558b0
d=pd.read_csv(src)
SEED=20261203
rng=np.random.default_rng(SEED)
# stratified 50% sample by source (round half up per stratum)
prio=set()
for s,g in d.groupby('source_short',sort=True):
    k=int(np.ceil(len(g)/2)); prio|=set(rng.choice(g.row_id.values,size=k,replace=False))
d['key']=d.source_short+'|'+d.location_in_source+'|'+d.drug+'|'+d.coformer.fillna('')
d['k']=d.groupby('key').cumcount()+1; d['n']=d.groupby('key').row_id.transform('count')
src_cite={s:f"{s} (DOI {doi})" for s,doi in zip(d.source_short,d.source_doi)}
fields=['stoichiometry','quantity_name_as_printed','value_as_printed','definition_class','denominator','measured_or_derived','medium_as_printed','medium_class','surfactant','surfactant_conc','pH_as_printed','temperature_as_printed','comment']
wb=openpyxl.Workbook(); ws=wb.active; ws.title='Extraction'
hdr=['row_id','priority_sample','source','location_in_source','drug','coformer','which_value_here']+fields
ws.append(hdr)
for c in ws[1]: c.font=Font(bold=True); c.fill=PatternFill('solid',fgColor='DDDDDD'); c.alignment=Alignment(wrap_text=True)
for _,r in d.iterrows():
    hint=f"value {r.k} of {r.n} printed for this drug/coformer at this location, in reading order" if r.n>1 else "the single value printed for this drug/coformer at this location"
    ws.append([r.row_id,'YES' if r.row_id in prio else 'no',src_cite[r.source_short],r.location_in_source,r.drug,r.coformer if isinstance(r.coformer,str) else '',hint]+['']*len(fields))
n=len(d)+1
classes='"K1,K2,D1,D1x,D2,D3,D4,D5,D5x,D6,D8,D9,S1,NEW (explain in comment)"'
mc='"neat-aqueous,neat-aqueous-buffer,surfactant-micellar,biorelevant-micellar,unstated"'
md='"measured,model-derived,third-party (quoted),cannot tell"'
for col,f in [(hdr.index('definition_class')+1,classes),(hdr.index('medium_class')+1,mc),(hdr.index('measured_or_derived')+1,md)]:
    dv=DataValidation(type='list',formula1=f,allow_blank=True); ws.add_data_validation(dv)
    L=openpyxl.utils.get_column_letter(col); dv.add(f'{L}2:{L}{n}')
widths=[7,9,48,34,14,22,40]+[14]*len(fields)
for i,w in enumerate(widths,1): ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width=w
ws.freeze_panes='H2'
cb=wb.create_sheet('Class codebook')
cb.append(['Class','Quantity','Definition as the source states it','Denominator','Status'])
for row in [
('K1','K_eu','ratio of coformer to drug concentrations at the drug/cocrystal eutectic (1:1); ideal-solution approximation to an activity ratio','[drug] at the eutectic','measured'),
('K2','K_eu','as K1 but 2:1 cocrystal, K_eu = 0.5(Sc/Sd)^3','[drug] at the eutectic','measured'),
('D1','SA','S_cocrystal/S_drug, eutectic-based equilibrium','S_drug, same aqueous medium','measured'),
('D1x','SA','as D1, but quoted from another study','unstated / other conditions','secondary'),
('D2','SA','S_cocrystal/S_drug, molar','S_drug in the stated buffer','measured'),
('D3','SA','SA = S_cc/S_R with S_R computed from a model','model-computed drug solubility','model-derived'),
('D4','SA','cocrystal-to-drug ratio in the same medium; no formula printed','S_drug, same medium','measured'),
('D5','solubility ratio','S_cocrystal(in medium)/S_drug(aqueous)','aqueous S_drug while numerator is in another medium','measured'),
('D5x','solubility ratio','as D5, quoted from earlier study','aqueous S_drug','secondary'),
('D6','SR_cocrystal','cocrystal in medium B / same cocrystal in medium A','the cocrystal itself, not the drug','measured; not an SA'),
('D8','SA','S_cocrystal/S_drug at the stated eutectic pH','S_drug, same medium','measured'),
('D9','peak supersaturation','peak supersaturation during dissolution','not an equilibrium ratio','measured; not an SA'),
('S1','SR_drug','drug in medium B / drug in medium A','S_drug in reference medium','measured')]: cb.append(row)
for c in cb[1]: c.font=Font(bold=True)
for L,w in zip('ABCDE',[8,18,70,40,20]): cb.column_dimensions[L].width=w
wb.save('Second_Extractor_Sheet_BLINDED.xlsx')
json.dump({'seed':SEED,'sampling_frame':'all 66 rows of data/sa_keu_audit.csv','design':'stratified by source, ceil(n/2) per source, numpy default_rng','priority_rows':sorted(prio)},open('sampling_record.json','w'),indent=1)
print(len(prio), sorted(prio))
