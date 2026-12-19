"""Extract only version-matched native five-dot to six-dot promotion recipes."""
import argparse,gzip,hashlib,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('definitions',type=Path);p.add_argument('recipes',type=Path);a=p.parse_args()
definitions_raw=a.definitions.read_bytes();recipes_raw=a.recipes.read_bytes()
definitions=json.loads(definitions_raw);recipes=json.loads(recipes_raw)
if definitions['version']!=recipes['version']:raise SystemExit('Game data versions differ')
mods={m['id']:m for m in definitions['data']};recipes={r['id']:r for r in recipes['data']};rows={}
for id,m in mods.items():
 target=mods.get(m.get('promotionId'));recipe=recipes.get(m.get('promotionRecipeId'))
 if m['rarity']!=5 or not target or target['rarity']!=6 or not recipe:continue
 if (m['slot'],m['setId'])!=(target['slot'],target['setId']):raise SystemExit('Promotion changes slot or set')
 if recipe.get('craftRequirement') or recipe.get('requiredEraLevel') or recipe.get('unlockLevel'):continue
 if not recipe['ingredients'] or any(c['minQuantity']<=0 or c['minQuantity']!=c['maxQuantity'] or not (c['type']==7 or c['type']==3 and c['id']=='GRIND') for c in recipe['ingredients']):continue
 rows[id]=dict(target=target['id'],targetRarity=target['rarity'],recipe=recipe)
result=dict(version=definitions['version'],sources=dict(definitionsSha256=hashlib.sha256(definitions_raw).hexdigest(),recipesSha256=hashlib.sha256(recipes_raw).hexdigest()),definitions=rows)
out=Path(__file__).resolve().parents[1]/'helper/mod-promotions.json.gz'
out.write_bytes(gzip.compress(json.dumps(result,sort_keys=True,separators=(',',':')).encode(),mtime=0))
print(f'{len(rows)} native promotion recipes extracted')
