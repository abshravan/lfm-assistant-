// Draws the 3D Mochi: the renderer, camera, lights and frame loop.
// createStage() throws if this computer can't draw 3D well.

const MAX_PIXEL_RATIO = 1.5;
const MIN_PIXEL_RATIO = 0.6;
// Frames per second. Lower while the language model needs the CPU, and asleep.
const FRAME_RATES = { thinking: 20, sleeping: 12 };
const FRAME_RATE = 30;

function createStage(container, animator, { onTap, onLost }) {
  // Without a real graphics chip the CPU would draw every frame, and slow down
  // the robot's voice, so the 2D Mochi is used. Not every browser respects
  // failIfMajorPerformanceCaveat, hence the check of the name.
  const renderer = new THREE.WebGLRenderer({
    antialias: true, alpha: true, powerPreference: "low-power", failIfMajorPerformanceCaveat: true });
  const gl = renderer.getContext();
  const info = gl.getExtension("WEBGL_debug_renderer_info");
  const chip = String(gl.getParameter(info ? info.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
  if (/swiftshader|llvmpipe|softpipe|software/i.test(chip)) {
    renderer.dispose();
    renderer.forceContextLoss();
    throw new Error(`no graphics chip (${chip})`);
  }
  const canvas = renderer.domElement;
  canvas.className = "mochi-canvas";
  container.append(canvas);

  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1, 1, 60);
  const sky = new THREE.HemisphereLight(0xffffff, 0xcfe6e0, 2.35);
  const sun = new THREE.DirectionalLight(0xfff4e0, 1.45);
  sun.position.set(-2.5, 6, 6);
  const model = createModel();
  scene.add(sky, sun, model.root);

  let pixelRatio = Math.min(window.devicePixelRatio || 1, MAX_PIXEL_RATIO);
  let request = 0, last = 0, slowFrames = 0;

  function resize() {
    const { clientWidth: width, clientHeight: height } = container;
    if (!width || !height) return;
    renderer.setPixelRatio(pixelRatio);
    renderer.setSize(width, height, false);
    camera.aspect = width / height;
    // Far enough back to fit Mochi with both arms out, and jumping.
    const halfAngle = Math.tan((camera.fov * Math.PI) / 360);
    const distance = Math.max(2.4 / halfAngle, 2.15 / (halfAngle * camera.aspect));
    camera.position.set(0, 2.5, distance);
    camera.lookAt(0, 2.08, 0);
    camera.updateProjectionMatrix();
    draw(0);
  }

  function draw(seconds) {
    model.apply(animator.update(seconds));
    renderer.render(scene, camera);
  }

  function frame(now) {
    request = requestAnimationFrame(frame);
    const wanted = 1000 / (FRAME_RATES[animator.playing] ?? FRAME_RATE);
    const passed = now - last;
    if (passed < wanted - 4) return; // the screen refreshes more often than needed
    last = now;
    draw(Math.min(passed, 100) / 1000);

    // Draw fewer pixels if this computer can't keep up.
    slowFrames = passed > wanted * 1.6 && passed < 1000 ? slowFrames + 1 : Math.max(0, slowFrames - 1);
    if (slowFrames > 30 && pixelRatio > MIN_PIXEL_RATIO) {
      pixelRatio = Math.max(MIN_PIXEL_RATIO, pixelRatio * 0.8);
      slowFrames = 0;
      resize();
    }
  }

  function run() {
    cancelAnimationFrame(request);
    if (document.hidden) return;
    last = performance.now();
    request = requestAnimationFrame(frame);
  }

  const raycaster = new THREE.Raycaster(), point = new THREE.Vector2();
  function tap(event) {
    const box = canvas.getBoundingClientRect();
    point.set(((event.clientX - box.left) / box.width) * 2 - 1, 1 - ((event.clientY - box.top) / box.height) * 2);
    raycaster.setFromCamera(point, camera);
    const [hit] = raycaster.intersectObjects(model.touchable, false);
    if (hit) onTap(hit.object.name || "body");
  }

  const resizes = new ResizeObserver(resize);
  resizes.observe(container);
  canvas.addEventListener("click", tap);
  canvas.addEventListener("webglcontextlost", onLost);
  document.addEventListener("visibilitychange", run);
  resize();
  run();

  return {
    refresh() {}, // it draws all the time anyway
    dispose() {
      cancelAnimationFrame(request);
      resizes.disconnect();
      canvas.removeEventListener("click", tap);
      canvas.removeEventListener("webglcontextlost", onLost);
      document.removeEventListener("visibilitychange", run);
      model.dispose();
      renderer.dispose();
      renderer.forceContextLoss();
      canvas.remove();
    },
  };
}
