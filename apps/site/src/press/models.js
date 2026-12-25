import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';

const urls = import.meta.glob('../assets/models/*.glb', { eager: true, query: '?url', import: 'default' });
const urlOf = (name) => urls[`../assets/models/${name}.glb`];

/** Bring every texture down to at most `cap` px before anything is uploaded: a 2048 px texture is 22 MB on the GPU. */
async function shrink(scene, cap) {
  const sources = new Set();
  scene.traverse((o) => {
    for (const m of [o.material].flat()) for (const v of Object.values(m ?? {})) if (v?.isTexture && v.source) sources.add(v.source);
  });
  await Promise.all(
    [...sources].map(async (src) => {
      const img = src.data;
      const k = cap / Math.max(img?.width ?? 0, img?.height ?? 0);
      if (!(k < 1)) return;
      src.data = await createImageBitmap(img, { resizeWidth: Math.round(img.width * k), resizeHeight: Math.round(img.height * k), resizeQuality: 'high' });
      img.close?.();
    }),
  );
}

/** Fetch and parse a model (meshopt-compressed, WebP textures). The caller owns it. */
export async function loadModel(name, cap = 1024) {
  const { scene } = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).loadAsync(urlOf(name));
  await shrink(scene, cap);
  return scene;
}
