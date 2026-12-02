"""Merge reviewed cartographic revisions without changing epoch identifiers."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'data/maps-catalog.json'
catalog=json.loads(path.read_text(encoding='utf-8'))
corrections=json.loads((ROOT/'data/alignment-corrections.json').read_text(encoding='utf-8'))
for correction in corrections:
    row=next(r for r in catalog if r['id']==correction['id'])
    row.update({k:correction[k] for k in ['pyramid','bounds','georeferencing','tileCount','status']})
    row['pyramid']['url']=row['pyramid']['url'].split('?')[0]+'?v=20261119-2'
    source_path=ROOT/'assets/epochs'/row['id']/'source.json'
    source=json.loads(source_path.read_text(encoding='utf-8'))
    source['pyramid']=row['pyramid']
    source_path.write_text(json.dumps(source,ensure_ascii=False,indent=2),encoding='utf-8')
replacements_path=ROOT/'data/russian-map-replacements.json'
if replacements_path.exists():
    for replacement in json.loads(replacements_path.read_text(encoding='utf-8')):
        if replacement.get('status')!='prepared':continue
        replacement['pyramid']['url']=replacement['pyramid']['url'].split('?')[0]+'?v=20261119-2'
        index=next(i for i,r in enumerate(catalog) if r['id']==replacement['id'])
        catalog[index]=replacement
        source_path=ROOT/'assets/epochs'/replacement['id']/'source.json'
        source=json.loads(source_path.read_text(encoding='utf-8'))
        source['pyramid']=replacement['pyramid']
        source_path.write_text(json.dumps(source,ensure_ascii=False,indent=2),encoding='utf-8')
path.write_text(json.dumps(catalog,ensure_ascii=False,indent=2),encoding='utf-8')
print('Integrated alignments:',[r['id'] for r in corrections])
