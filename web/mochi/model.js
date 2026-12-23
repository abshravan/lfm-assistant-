// Mochi in 3D, built from simple shapes. Every part moves on its own.
// createModel() returns { root, touchable, apply(pose), dispose() }.

const COLOURS = {
  mint: 0xa8e6cf, teal: 0x35b5ac, navy: 0x22264d, yellow: 0xffd447,
  cream: 0xfff5e4, coral: 0xff8a80, pupil: 0x3985d7, mouth: 0xc9505f, shadow: "90, 80, 110",
};

const HEAD = { x: 1.5, y: 1.17, z: 1.15 };       // half sizes
const PLATE = { x: 1.2, y: 0.84, roundness: 2.5 }; // the dark screen on the front
const EYE = { x: 0.37, y: 0.13, width: 0.31, height: 0.38 };
const NECK_Y = 1.35;

// How far forward the screen is at a point of the face. Everything on the face
// uses this, so it follows the curve of the head.
function faceZ(x, y) {
  return HEAD.z * Math.sqrt(Math.max(0.05, 1 - (x / HEAD.x) ** 2 - (y / HEAD.y) ** 2)) + 0.02;
}

function plateEdge(angle, grow = 0) {
  const round = (value) => Math.sign(value) * Math.abs(value) ** (2 / PLATE.roundness);
  return [(PLATE.x + grow) * round(Math.cos(angle)), (PLATE.y + grow) * round(Math.sin(angle))];
}

function createModel() {
  const disposables = [];
  const keep = (thing) => { disposables.push(thing); return thing; };

  const matte = (color) => keep(new THREE.MeshLambertMaterial({ color }));
  const flat = (color) => keep(new THREE.MeshBasicMaterial({ color, side: THREE.DoubleSide }));
  // Drawings on the screen are painted in layers, not compared by depth: they
  // are too close together for that.
  const drawing = (color) => keep(new THREE.MeshBasicMaterial({
    color, side: THREE.DoubleSide, depthTest: false, depthWrite: false }));
  const layer = (number, ...meshes) => meshes.forEach((mesh) => { mesh.renderOrder = number; });
  const mint = matte(COLOURS.mint), teal = matte(COLOURS.teal), yellow = matte(COLOURS.yellow);
  // The face is a screen, so light doesn't change its colours.
  const screen = flat(COLOURS.navy);
  const navy = drawing(COLOURS.navy), cream = drawing(COLOURS.cream), coral = drawing(COLOURS.coral);
  const blue = drawing(COLOURS.pupil), inside = drawing(COLOURS.mouth), gold = flat(COLOURS.yellow);

  const ball = keep(new THREE.SphereGeometry(1, 40, 28));
  const disc = keep(new THREE.CircleGeometry(1, 40));

  function add(parent, geometry, material, [x, y, z] = [0, 0, 0], [sx, sy, sz] = [1, 1, 1]) {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x, y, z);
    mesh.scale.set(sx, sy, sz);
    parent.add(mesh);
    return mesh;
  }

  function group(parent, x = 0, y = 0, z = 0) {
    const result = new THREE.Group();
    result.position.set(x, y, z);
    parent.add(result);
    return result;
  }

  // Bend a flat shape, centred on (cx, cy), onto the face.
  function onFace(geometry, cx, cy) {
    const points = geometry.attributes.position;
    for (let i = 0; i < points.count; i++) {
      points.setZ(i, faceZ(cx + points.getX(i), cy + points.getY(i)));
    }
    return keep(geometry);
  }

  const oval = (width, height) => new THREE.CircleGeometry(1, 40).scale(width, height, 1);

  // A line with round ends, drawn as a row of dots like a felt-tip pen.
  function stroke(points, thickness) {
    const curve = new THREE.CatmullRomCurve3(points.map(([x, y]) => new THREE.Vector3(x, y, 0)));
    const dots = 36, sides = 14, positions = [], index = [];
    for (let d = 0; d < dots; d++) {
      const { x, y } = curve.getPoint(d / (dots - 1));
      const centre = positions.length / 3;
      positions.push(x, y, 0);
      for (let s = 0; s < sides; s++) {
        const angle = (s / sides) * Math.PI * 2;
        positions.push(x + thickness * Math.cos(angle), y + thickness * Math.sin(angle), 0);
        index.push(centre, centre + 1 + s, centre + 1 + ((s + 1) % sides));
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(positions), 3));
    geometry.setIndex(index);
    return geometry;
  }

  /* ---------- Body ---------- */

  const root = new THREE.Group();
  const shadow = add(root, keep(new THREE.PlaneGeometry(3.6, 1.5)), shadowMaterial(), [0, 0.02, 0.1]);
  shadow.rotation.x = -Math.PI / 2;

  const feet = [-1, 1].map((side) => {
    const foot = group(root, side * 0.36, 0.25, 0.12);
    add(foot, ball, mint, [0, 0, 0], [0.34, 0.25, 0.38]);
    return foot;
  });

  const body = group(root);
  const torso = add(body, ball, mint, [0, 0.86, 0], [0.71, 0.56, 0.6]);
  const belly = add(body, ball, yellow, [0, 0.9, 0.56], [0.18, 0.18, 0.09]);

  const arms = [-1, 1].map((side) => {
    const arm = group(body, side * 0.56, 1.08, 0.12);
    // After the face, so a hand can be in front of it.
    layer(6, add(arm, ball, mint, [0, -0.36, 0], [0.235, 0.43, 0.235]));
    return arm;
  });

  /* ---------- Head ---------- */

  const neck = group(body, 0, NECK_Y, 0);
  const head = group(neck, 0, 1, 0);
  const skull = add(head, ball, mint, [0, 0, 0], [HEAD.x, HEAD.y, HEAD.z]);
  const ears = [-1, 1].map((side) => add(head, ball, teal, [side * 1.5, -0.03, 0], [0.27, 0.45, 0.42]));

  const antenna = group(head, 0, HEAD.y - 0.04, 0);
  const stem = new THREE.CatmullRomCurve3(
    [[0, 0], [0.04, 0.2], [0.17, 0.36], [0.4, 0.42]].map(([x, y]) => new THREE.Vector3(x, y, 0)));
  add(antenna, keep(new THREE.TubeGeometry(stem, 20, 0.075, 12)), teal);
  const tip = add(antenna, ball, yellow, [0.56, 0.42, 0], [0.22, 0.22, 0.22]);

  /* ---------- Face ---------- */

  const face = group(head);
  layer(1, add(face, plateGeometry(), screen));
  // A soft rim, so the screen looks set into the head.
  const rim = [];
  for (let i = 0; i < 64; i++) {
    const [x, y] = plateEdge((i / 64) * Math.PI * 2, 0.03);
    rim.push(new THREE.Vector3(x, y, faceZ(x, y) - 0.035));
  }
  layer(5, add(face, keep(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(rim, true), 128, 0.065, 10, true)), mint));

  for (const side of [-1, 1]) {
    layer(2, add(face, onFace(oval(0.145, 0.145), side * 0.83, -0.27), coral, [side * 0.83, -0.27, 0]));
  }

  const eyes = [-1, 1].map((side) => {
    const cx = side * EYE.x, cy = EYE.y;
    const eye = group(face, cx, cy, 0);
    const mark = (points, material) => {
      const mesh = add(eye, onFace(stroke(points, 0.034), cx, cy), material);
      layer(4, mesh);
      mesh.visible = false;
      return mesh;
    };
    const arc = (bend, y) => [[-0.17, y], [-0.1, y + bend * 0.75], [0, y + bend], [0.1, y + bend * 0.75], [0.17, y]];
    const corner = (size) => [[-size, 0.12], [-size * 0.2, 0.06], [size, 0], [-size * 0.2, -0.06], [-size, -0.12]]
      .map(([x, y]) => [x * -side, y]);
    const parts = {
      group: eye,
      side,
      white: add(eye, onFace(oval(EYE.width, EYE.height), cx, cy), cream),
      pupil: add(eye, onFace(oval(0.1, 0.125), 0, 0), blue),
      brow: add(face, onFace(stroke([[-0.13, 0], [0, 0.03], [0.13, 0]], 0.026), cx, 0.6), cream, [cx, 0.6, 0]),
      marks: {
        happy: mark(arc(0.13, -0.05), navy),
        squint: mark(corner(0.13), navy),
        sleep: mark(arc(-0.13, 0.05), cream),
        wink: mark(corner(0.17), cream),
      },
    };
    layer(2, parts.white);
    layer(3, parts.pupil);
    layer(4, parts.brow);
    parts.whole = parts.white.geometry.attributes.position.clone();
    parts.lid = 0;
    return parts;
  });

  const mouth = group(face, 0, -0.36, 0);
  const lips = add(mouth, stripGeometry(), inside);
  const tongue = add(mouth, stripGeometry(), coral);
  layer(2, lips);
  layer(3, tongue);

  /* ---------- Marks in the air ---------- */

  const sparks = [-1, 1].map((side) => {
    const spark = group(root, side * 1.45, 3.2, 0.4);
    for (const [angle, distance] of [[-0.5, 0.4], [0, 0.45], [0.5, 0.4]]) {
      const ray = add(spark, disc, gold, [0, 0, 0], [0.045, 0.16, 1]);
      const direction = -side * (0.85 + angle);
      ray.position.set(-Math.sin(direction) * distance, Math.cos(direction) * distance, 0);
      ray.rotation.z = direction;
    }
    return spark;
  });

  const question = group(root, 1.72, 3.55, 0.4);
  add(question, keep(stroke([[-0.13, 0.13], [-0.09, 0.24], [0.04, 0.27], [0.14, 0.17], [0.09, 0.05], [0, -0.03], [0, -0.1]], 0.04)), gold);
  add(question, disc, gold, [0, -0.24, 0], [0.05, 0.05, 1]);

  /* ---------- Special shapes ---------- */

  function shadowMaterial() {
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 128;
    const context = canvas.getContext("2d");
    const gradient = context.createRadialGradient(64, 64, 0, 64, 64, 64);
    gradient.addColorStop(0, `rgba(${COLOURS.shadow}, 0.42)`);
    gradient.addColorStop(0.5, `rgba(${COLOURS.shadow}, 0.2)`);
    gradient.addColorStop(1, `rgba(${COLOURS.shadow}, 0)`);
    context.fillStyle = gradient;
    context.fillRect(0, 0, 128, 128);
    return keep(new THREE.MeshBasicMaterial({
      map: keep(new THREE.CanvasTexture(canvas)), transparent: true, depthWrite: false }));
  }

  function plateGeometry() {
    const rings = 10, sides = 72, positions = [], index = [];
    for (let r = 0; r <= rings; r++) {
      for (let s = 0; s < sides; s++) {
        const [x, y] = plateEdge((s / sides) * Math.PI * 2);
        positions.push((x * r) / rings, (y * r) / rings, 0);
        if (r === rings) continue;
        const a = r * sides + s, b = r * sides + ((s + 1) % sides);
        index.push(a, a + sides, b, b, a + sides, b + sides);
      }
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array(positions), 3));
    geometry.setIndex(index);
    return onFace(geometry, 0, 0);
  }

  // Pairs of points, upper and lower, that setStrip() moves.
  function stripGeometry() {
    const geometry = keep(new THREE.BufferGeometry()), index = [];
    for (let i = 0; i < MOUTH_COLUMNS; i++) index.push(2 * i, 2 * i + 1, 2 * i + 2, 2 * i + 2, 2 * i + 1, 2 * i + 3);
    geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array((MOUTH_COLUMNS + 1) * 6), 3));
    geometry.setIndex(index);
    return geometry;
  }

  function setStrip(mesh, columns, upper, lower) {
    const points = mesh.geometry.attributes.position;
    columns.forEach((column, i) => {
      [column[upper], column[lower]].forEach((y, row) => {
        points.setXYZ(2 * i + row, column.x, y, faceZ(column.x, mouth.position.y + y));
      });
    });
    points.needsUpdate = true;
  }
  lips.frustumCulled = tongue.frustumCulled = false; // their size changes

  function setEyelid(eye, lid) {
    if (Math.abs(lid - eye.lid) < 0.002) return;
    eye.lid = lid;
    const points = eye.white.geometry.attributes.position;
    for (let i = 0; i < points.count; i++) {
      points.setY(i, Math.min(eye.whole.getY(i), eyelidY(lid, eye.whole.getX(i) * eye.side)));
    }
    points.needsUpdate = true;
  }

  /* ---------- Pose ---------- */

  const down = new THREE.Vector3(0, -1, 0), direction = new THREE.Vector3();

  function apply(p) {
    body.position.y = p.bodyY;
    body.rotation.z = p.bodyRoll;
    const stretch = 1 + 0.012 * p.breath - p.squash;
    body.scale.set(2 - stretch, stretch, 2 - stretch);
    shadow.scale.setScalar(Math.max(0.6, 1 - p.bodyY * 0.6));

    feet.forEach((foot, i) => {
      const side = i ? 1 : -1, kick = i ? p.footR : p.footL;
      foot.position.set(side * (0.36 + 0.22 * kick), 0.25 + 0.22 * kick + p.bodyY * 0.85, 0.12 + 0.1 * kick);
      foot.rotation.z = side * 0.6 * kick;
    });

    arms[0].quaternion.setFromUnitVectors(down, direction.set(p.armLx, p.armLy, p.armLz).normalize());
    arms[1].quaternion.setFromUnitVectors(down, direction.set(p.armRx, p.armRy, p.armRz).normalize());

    neck.rotation.set(p.headPitch, p.headYaw, p.headRoll);
    neck.position.y = NECK_Y + 0.015 * p.breath;
    antenna.rotation.z = p.antenna + 0.03 * p.breath;

    for (const eye of eyes) {
      const mode = p.eyes === "wink" && eye.side < 0 ? "open" : p.eyes;
      const onlyMark = mode === "sleep" || mode === "wink";
      eye.white.visible = !onlyMark;
      eye.pupil.visible = mode === "open";
      for (const name in eye.marks) eye.marks[name].visible = name === mode;
      eye.group.scale.set(p.eyeSize, p.eyeSize * p.eyesOpen, 1);

      const x = p.lookX * 0.15, y = p.lookY * 0.19;
      eye.pupil.position.set(x, y, faceZ(eye.side * EYE.x + x, EYE.y + y) - faceZ(0, 0));

      setEyelid(eye, Math.max(0, p.lid));

      eye.brow.visible = p.brow > 0.02;
      eye.brow.scale.set(p.brow, p.brow, 1);
      eye.brow.rotation.z = -eye.side * 0.3 * p.brow;
    }

    const columns = mouthColumns(p);
    setStrip(lips, columns, "top", "bottom");
    setStrip(tongue, columns, "tongue", "bottom");
    tongue.visible = p.mouthOpen > 0.06;

    [[sparks[0], p.sparkL], [sparks[1], p.sparkR], [question, p.question]].forEach(([mark, size]) => {
      mark.visible = size > 0.02;
      mark.scale.setScalar(Math.max(0.01, size));
    });
  }

  // The part names that a tap can hit.
  skull.name = "head";
  face.children.forEach((mesh) => { mesh.name = "head"; });
  ears.forEach((ear) => { ear.name = "head"; });
  tip.name = "head";
  torso.name = belly.name = "belly";
  const touchable = [skull, ...ears, tip, torso, belly, ...arms.map((arm) => arm.children[0]), ...feet.map((foot) => foot.children[0])];

  return { root, touchable, apply, dispose: () => disposables.forEach((thing) => thing.dispose()) };
}
