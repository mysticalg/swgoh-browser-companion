"""Export the verified native space-combat environment for the Fleet view."""
import json, sys
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'work' / 'python'))

import ship_hangar_export as base
from extract_cantina_assets import DEFAULT_CACHE, load_bundle, transform_maps, renderer_parts

BUNDLE = 'env_space_deathstar_01_pre'
OUT = ROOT / 'assets' / 'ship-hangar-space'


class SpaceGlb(base.NativeGlb):
    """Keep the environment's decoded textures in its own admitted package."""
    def texture(self, texture):
        index = super().texture(texture)
        meta = self.textures[index]['extras']
        if not meta['file'].startswith('ship-hangar-space/'):
            meta['file'] = 'ship-hangar-space/' + meta['file']
        self.images[index]['uri'] = '../' + meta['file']
        return index


def export_environment():
    OUT.mkdir(parents=True, exist_ok=True)
    # NativeGlb writes decoded textures through the module-level output root.
    base.OUT = OUT
    env, path, asset_file = load_bundle(DEFAULT_CACHE, BUNDLE)
    builtin = Path('C:/Program Files/EA Games/SWGoH/SWGoH_Data/Resources/unity default resources')
    if builtin.exists():
        env.load_file(str(builtin))
    objects = [o for o in env.objects if o.assets_file.name == asset_file]
    game_objects, transforms, by_game_object, world, active = transform_maps(objects, activate_roots=True)
    glb = SpaceGlb(room=True)
    renderer_parts(env, asset_file, game_objects, by_game_object, world, active, glb)
    if not glb.meshes:
        raise RuntimeError('Native space environment contains no renderable geometry')
    target = OUT / 'space-deathstar.glb'
    target.parent.mkdir(parents=True, exist_ok=True)
    bundle_sha = base.sha(path.read_bytes())
    glb.write(target, {
        'sourceBundle': BUNDLE,
        'sourceBundleSha256': bundle_sha,
        'nativeEnvironment': BUNDLE,
        'normalization': None,
        'sourceToDisplay': 'One Fz reflection; original source geometry and UVs',
        'displayRole': 'Fleet/outside-hangar space-combat environment',
    })
    doc, metrics = base.validate(target)
    components = []
    for obj in objects:
        if obj.type.name in ('Light', 'MonoBehaviour', 'RotateSelf', 'LookAtObject', 'EnvironmentComponent', 'EnvironmentLightmapIndices'):
            components.append({'type': obj.type.name, 'id': str(obj.path_id), 'native': obj.read_typetree()})
    record = {
        'schema': 'original-space-environment/v1',
        'bundle': BUNDLE,
        'bundleSha256': bundle_sha,
        'assetFile': asset_file,
        'file': 'ship-hangar-space/space-deathstar.glb',
        'sha256': metrics['sha256'],
        'bytes': metrics['bytes'],
        'vertices': metrics['vertices'],
        'meshes': metrics['meshes'],
        'bounds': metrics['bounds'],
        'components': components,
        'nativeShaders': sorted({m['extras']['nativeMaterial']['shader'] for m in doc.get('materials', [])}),
        'source': 'Installed native SWGoH cache; exact bundle identity retained',
        'parity': 'Original source geometry/material inputs; environment shader adapters are documented separately',
    }
    (OUT / 'source.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    export_environment()
