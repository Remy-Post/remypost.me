/** Sizing and hit volumes for the engraved objects. Imports three, so reach it only from press code. */
import { Box3, BoxGeometry, Mesh, MeshBasicMaterial, Vector3 } from 'three';

/**
 * Scale a model so its largest dimension is 1, with its footprint centred and its base on y = 0, inside `fit` (a Group).
 * Call it before the model is added to `fit`. Returns the scaled size.
 */
export function normalise(model, fit) {
  model.updateMatrixWorld(true);
  const box = new Box3().setFromObject(model, true);
  const size = box.getSize(new Vector3());
  const mid = box.getCenter(new Vector3());
  const k = 1 / Math.max(size.x, size.y, size.z);
  fit.scale.setScalar(k);
  fit.position.set(-mid.x * k, -box.min.y * k, -mid.z * k);
  return size.multiplyScalar(k);
}

const hitMaterial = new MeshBasicMaterial({ visible: false });

/**
 * An invisible box over `node`'s bounds, grown by `pad` metres and added to `node` itself so it moves with it, that the
 * pointer ray tests instead of the node's own thousands of triangles. `id` names what it stands for. Call it once the
 * model is at its rest pose and not yet inside the scene (so only the model's own transforms count).
 */
export function hitBox(root, node, id, pad = 0.002) {
  root.updateMatrixWorld(true);
  node.updateWorldMatrix(true, true);
  const inv = node.matrixWorld.clone().invert();
  const scale = new Vector3().setFromMatrixScale(node.matrixWorld);
  const box = new Box3().setFromObject(node, true).applyMatrix4(inv);
  const size = box.getSize(new Vector3());
  size.x += (2 * pad) / scale.x;
  size.y += (2 * pad) / scale.y;
  size.z += (2 * pad) / scale.z;
  const mesh = new Mesh(new BoxGeometry(size.x, size.y, size.z), hitMaterial);
  box.getCenter(mesh.position);
  mesh.userData.hit = id;
  mesh.visible = false;
  node.add(mesh);
  mesh.updateMatrixWorld(true);
  return mesh;
}

/** The first hit's id among `boxes` for `raycaster`, or null. */
export function pickId(raycaster, boxes) {
  const hits = boxes.length ? raycaster.intersectObjects(boxes, false) : [];
  return hits.length ? hits[0].object.userData.hit : null;
}
