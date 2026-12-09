import fs from 'node:fs';
import { gunzipSync, inflateSync } from 'node:zlib';

const [left, right, output] = process.argv.slice(2);
if (!output) throw new Error('Usage: node prepare-anatomy.mjs left.gii.gz right.gii.gz brain.glb');

const document = {
  asset: { version: '2.0', copyright: 'FreeSurfer fsaverage5. See NOTICE.txt and FreeSurfer license.' },
  scene: 0, scenes: [{ nodes: [0, 1] }], nodes: [], meshes: [],
  accessors: [], bufferViews: [], buffers: [],
};
const chunks = [];
let offset = 0;

function append(data, target, accessor) {
  document.bufferViews.push({ buffer: 0, byteOffset: offset, byteLength: data.length, target });
  document.accessors.push({ bufferView: document.bufferViews.length - 1, ...accessor });
  chunks.push(data);
  offset += data.length;
  return document.accessors.length - 1;
}

function extract(xml, intent) {
  const match = xml.match(new RegExp('<DataArray Intent="NIFTI_INTENT_' + intent + '"([^>]+)>[\\s\\S]*?<Data>([\\s\\S]*?)</Data>'));
  if (!match || !match[1].includes('Endian="LittleEndian"') || !match[1].includes('Encoding="GZipBase64Binary"')) {
    throw new Error('Unsupported GIFTI encoding for ' + intent);
  }
  return inflateSync(Buffer.from(match[2], 'base64'));
}

for (const [name, file] of [['Cortex_L', left], ['Cortex_R', right]]) {
  const xml = gunzipSync(fs.readFileSync(file)).toString('utf8');
  const positions = extract(xml, 'POINTSET');
  const sourceIndices = extract(xml, 'TRIANGLE');
  const vertexCount = positions.length / 12;
  if (vertexCount !== 10242 || sourceIndices.length !== 20480 * 12) throw new Error('Unexpected fsaverage5 mesh dimensions.');
  const min = [Infinity, Infinity, Infinity];
  const max = [-Infinity, -Infinity, -Infinity];
  for (let index = 0; index < positions.length; index += 4) {
    const axis = (index / 4) % 3;
    const value = positions.readFloatLE(index);
    if (!Number.isFinite(value)) throw new Error('Non-finite vertex.');
    min[axis] = Math.min(min[axis], value);
    max[axis] = Math.max(max[axis], value);
  }
  const compact = Buffer.alloc(sourceIndices.length / 2);
  for (let index = 0; index < sourceIndices.length; index += 4) {
    const vertex = sourceIndices.readInt32LE(index);
    if (vertex < 0 || vertex >= vertexCount) throw new Error('Invalid triangle index.');
    compact.writeUInt16LE(vertex, index / 2);
  }
  const position = append(positions, 34962, { componentType: 5126, count: vertexCount, type: 'VEC3', min, max });
  const indices = append(compact, 34963, { componentType: 5123, count: compact.length / 2, type: 'SCALAR' });
  document.nodes.push({ name, mesh: document.meshes.length });
  document.meshes.push({ primitives: [{ attributes: { POSITION: position }, indices }] });
}
document.buffers.push({ byteLength: offset });
const json = Buffer.from(JSON.stringify(document));
const paddedJson = Buffer.concat([json, Buffer.alloc((4 - json.length % 4) % 4, 0x20)]);
const header = Buffer.alloc(20);
header.write('glTF');
header.writeUInt32LE(2, 4);
header.writeUInt32LE(28 + paddedJson.length + offset, 8);
header.writeUInt32LE(paddedJson.length, 12);
header.write('JSON', 16);
const binaryHeader = Buffer.alloc(8);
binaryHeader.writeUInt32LE(offset);
binaryHeader.writeUInt32LE(0x004e4942, 4);
fs.writeFileSync(output, Buffer.concat([header, paddedJson, binaryHeader, ...chunks]));
console.log(output + ': 40,960 triangles, ' + fs.statSync(output).size + ' bytes');
