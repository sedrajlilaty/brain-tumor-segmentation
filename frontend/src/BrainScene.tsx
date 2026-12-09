import { Canvas, useFrame, useLoader, useThree } from '@react-three/fiber';
import { useEffect, useMemo, useRef, type RefObject } from 'react';
import { Box3, MathUtils, Mesh, MeshPhysicalMaterial, PerspectiveCamera, PointLight, Spherical, Vector3 } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import gsap from 'gsap';
import { ScrollTrigger } from 'gsap/ScrollTrigger';
import type { ViewAction } from './BrainViewer';

gsap.registerPlugin(ScrollTrigger);

interface SceneProps {
  command: RefObject<ViewAction[]>;
  requestFrame: RefObject<(() => void) | null>;
  visible: boolean;
  reducedMotion: boolean;
  paused: boolean;
  scrollLinked: boolean;
  onReady: () => void;
  onFailure: () => void;
}

const home = new Spherical(4.82, 1.22, 1.17);
const verticalFov = 36;
const modelDiameter = 4.05;
const scrollTravel = 0.55;
const initialPosition = new Vector3().setFromSpherical(home).toArray();

function Anatomy({ command, requestFrame, reducedMotion, paused, scrollLinked, onReady, onFailure }: SceneProps) {
  const { gl, camera, size, invalidate } = useThree();
  const source = useLoader(GLTFLoader, '/anatomy/brain.glb');
  const controls = useRef<OrbitControls | null>(null);
  const light = useRef<PointLight>(null);
  const progress = useRef(0);
  const fittedDistance = useRef<number | null>(null);
  const exploring = useRef(false);
  const priorProgress = useRef(0);
  const view = useRef(new Spherical());
  const goal = useRef<Spherical | null>(null);
  const interacting = useRef(false);
  const pointerStart = useRef<[number, number] | null>(null);
  const resolution = useRef({ elapsed: 0, frames: 0 });
  const { model, material, center, scale, radius } = useMemo(() => {
    const model = source.scene.clone(true);
    const material = new MeshPhysicalMaterial({
      color: '#9fb3a8', roughness: 0.76, metalness: 0.015, specularIntensity: 0.27,
      sheen: 0.11, sheenColor: '#bacfc3', sheenRoughness: 0.9,
    });
    model.traverse(object => {
      if (object instanceof Mesh) {
        object.geometry.computeVertexNormals();
        object.material = material;
      }
    });
    const box = new Box3().setFromObject(model);
    const center = box.getCenter(new Vector3());
    const scale = modelDiameter / box.getSize(new Vector3()).length();
    const vertex = new Vector3();
    let radiusSquared = 0;
    model.traverse(object => {
      if (!(object instanceof Mesh)) return;
      const positions = object.geometry.getAttribute('position');
      for (let index = 0; index < positions.count; index++) {
        vertex.fromBufferAttribute(positions, index).applyMatrix4(object.matrixWorld);
        radiusSquared = Math.max(radiusSquared, vertex.distanceToSquared(center));
      }
    });
    return { model, material, center, scale, radius: Math.sqrt(radiusSquared) * scale };
  }, [source]);

  // The centered vertex sphere stays in frame at every rotation angle.
  const aspect = Math.max(0.01, Math.min(1, size.width / Math.max(1, size.height)));
  const halfFov = MathUtils.degToRad(verticalFov / 2);
  const safeHalfAngle = Math.atan(0.9 * aspect * Math.tan(halfFov));
  const fitDistance = radius / Math.sin(safeHalfAngle);
  const restingDistance = fitDistance + (scrollLinked ? scrollTravel : 0);
  const maxDistance = Math.max(8.5, restingDistance * 1.5);

  useEffect(() => () => material.dispose(), [material]);

  useEffect(() => {
    requestFrame.current = invalidate;
    return () => { requestFrame.current = null; };
  }, [invalidate, requestFrame]);

  useEffect(() => {
    const element = gl.domElement;
    const orbit = new OrbitControls(camera, element);
    orbit.enablePan = false;
    element.style.touchAction = 'pan-y';
    orbit.minDistance = 2.65;
    orbit.maxDistance = 8.5;
    orbit.minPolarAngle = 0.22;
    orbit.maxPolarAngle = Math.PI - 0.22;
    // Page scrolling stays native. Zoom with pinch, modifier-wheel, or visible controls.

    const wheel = (event: WheelEvent) => {
      event.stopImmediatePropagation();
      if (!event.ctrlKey && !event.metaKey && !document.fullscreenElement?.contains(element)) return;
      event.preventDefault();
      command.current.push(event.deltaY > 0 ? 'out' : 'in');
      invalidate();
    };
    const interrupt = () => { goal.current = null; interacting.current = true; };
    const release = () => { interacting.current = false; };
    orbit.addEventListener('end', release);
    orbit.addEventListener('change', () => invalidate());
    orbit.addEventListener('start', interrupt);
    element.addEventListener('wheel', wheel, { passive: false, capture: true });
    element.addEventListener('webglcontextlost', onFailure);
    controls.current = orbit;
    orbit.update();
    return () => {
      orbit.dispose();
      controls.current = null;
      element.removeEventListener('wheel', wheel, true);
      element.removeEventListener('webglcontextlost', onFailure);
    };
  }, [camera, command, gl, invalidate, onFailure]);

  useEffect(() => {
    if (!scrollLinked || reducedMotion || paused) return;
    const trigger = ScrollTrigger.create({
      trigger: '.opening', start: 'top top', end: 'bottom bottom',
      onUpdate: self => { progress.current = self.progress; },
    });
    return () => { trigger.kill(); };
  }, [paused, reducedMotion, scrollLinked]);

  useFrame(({ pointer, viewport, setDpr }, delta) => {
    if (!controls.current) return;
    const dt = Math.min(delta, 0.1);
    if (light.current) {
      const x = reducedMotion || paused ? 0 : pointer.x * 2.6;
      const y = reducedMotion || paused ? 1.3 : pointer.y * 2 + 1.3;
      light.current.position.x = MathUtils.damp(light.current.position.x, x, 5, dt);
      light.current.position.y = MathUtils.damp(light.current.position.y, y, 5, dt);
    }

    const current = view.current.setFromVector3(camera.position);
    if (fittedDistance.current !== restingDistance) {
      const ratio = fittedDistance.current === null ? 1 : current.radius / fittedDistance.current;
      current.radius = exploring.current ? MathUtils.clamp(restingDistance * ratio, 2.65, maxDistance) : restingDistance;
      camera.position.setFromSpherical(current);
      controls.current.maxDistance = maxDistance;
      if (camera instanceof PerspectiveCamera) {
        camera.far = Math.max(35, maxDistance + radius);
        camera.updateProjectionMatrix();
      }
      goal.current = null;
      fittedDistance.current = restingDistance;
    }
    if (interacting.current && current.radius < fitDistance - 0.001) exploring.current = true;
    for (const action of command.current.splice(0)) {
      const next = goal.current ?? current.clone();
      switch (action) {
        case 'reset':
          next.copy(home);
          next.radius = restingDistance;
          exploring.current = false;
          priorProgress.current = progress.current;
          break;
        case 'focus': exploring.current = true; next.radius = Math.min(next.radius, restingDistance * 0.72); break;
        case 'in': exploring.current = true; next.radius *= 0.85; break;
        case 'out': next.radius *= 1.17; break;
        case 'left': next.theta -= 0.23; break;
        case 'right': next.theta += 0.23; break;
        case 'up': next.phi -= 0.19; break;
        case 'down': next.phi += 0.19; break;
      }
      next.radius = MathUtils.clamp(next.radius, exploring.current ? 2.65 : fitDistance, maxDistance);
      next.phi = MathUtils.clamp(next.phi, 0.22, Math.PI - 0.22);
      goal.current = next;
    }

    const change = progress.current - priorProgress.current;
    priorProgress.current = progress.current;
    if (!paused && !reducedMotion && change && !interacting.current) {
      const next = goal.current ?? current.clone();
      next.theta += change * 1.05;
      const floor = exploring.current ? 2.65 : fitDistance;
      next.radius = MathUtils.clamp(next.radius - change * scrollTravel, floor, maxDistance);
      next.phi = MathUtils.clamp(next.phi + change * 0.27, 0.22, Math.PI - 0.22);
      goal.current = next;
    }
    const target = goal.current;
    if (target) {
      const blend = reducedMotion ? 1 : 1 - Math.exp(-7 * dt);
      const turn = Math.atan2(Math.sin(target.theta - current.theta), Math.cos(target.theta - current.theta));
      current.theta += turn * blend;
      current.phi = MathUtils.lerp(current.phi, target.phi, blend);
      current.radius = MathUtils.lerp(current.radius, target.radius, blend);
      camera.position.setFromSpherical(current);
      if (reducedMotion || Math.abs(turn) + Math.abs(target.phi - current.phi) + Math.abs(target.radius - current.radius) < 0.003) {
        goal.current = null;
      } else if (paused) {
        invalidate();
      }
    } else if (!paused && !reducedMotion && !interacting.current && !exploring.current) {
      current.theta += dt * 0.095;
      camera.position.setFromSpherical(current);
    }
    controls.current.update();

    const sample = resolution.current;
    sample.elapsed += dt;
    sample.frames++;
    if (sample.elapsed >= 1.8) {
      const fps = sample.frames / sample.elapsed;
      if (fps < 35 && viewport.dpr > 0.75) setDpr(Math.max(0.75, viewport.dpr - 0.25));
      sample.elapsed = 0;
      sample.frames = 0;
    }

    if (!gl.domElement.dataset.modelReady) {
      gl.domElement.dataset.modelReady = 'true';
      performance.mark('observatory-model-ready');
      onReady();
    }
  });

  return (
    <>
      <ambientLight color="#bac8c2" intensity={0.44} />
      <directionalLight color="#f1eee0" intensity={3.1} position={[-0.6, 3.4, 3.3]} />
      <directionalLight color="#79cda9" intensity={3.0} position={[-3, 1.4, -2.2]} />
      <directionalLight color="#afc8ca" intensity={0.85} position={[2, -1.5, -3]} />
      <pointLight ref={light} color="#b9e8ca" intensity={3.1} position={[0, 1.3, 3.3]} decay={2} />
      <group scale={scale} rotation={[-Math.PI / 2, 0, 0]} onPointerDown={event => { pointerStart.current = [event.clientX, event.clientY]; }}
        onClick={event => {
          const start = pointerStart.current;
          pointerStart.current = null;
          if (start && Math.hypot(event.clientX - start[0], event.clientY - start[1]) < 5) {
            command.current.push('focus');
            invalidate();
          }
        }}
        onPointerMissed={() => { pointerStart.current = null; }}>
        <primitive object={model} position={center.clone().negate()} />
      </group>
    </>
  );
}

export default function BrainScene(props: SceneProps) {
  return (
    <div className="canvas-layer">
      <Canvas camera={{ position: initialPosition, fov: verticalFov, near: 0.1, far: 35 }}
        dpr={Math.min(devicePixelRatio, innerWidth < 700 ? 1 : 1.5)}
        frameloop={!props.visible ? 'never' : props.paused || props.reducedMotion ? 'demand' : 'always'}
        gl={{ alpha: true, antialias: true, powerPreference: 'default' }}>
        <Anatomy {...props} />
      </Canvas>
    </div>
  );
}
