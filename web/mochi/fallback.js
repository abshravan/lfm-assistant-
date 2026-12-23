// A 2D Mochi for computers without 3D graphics. It shows the same poses, but
// stands still: it is drawn again only when something changes.
// The drawing uses the same units as the 3D model, with y pointing up.

const FALLBACK_SVG = `
<svg class="mochi-canvas" viewBox="-2.3 -4.5 4.6 4.7" aria-hidden="true">
  <g transform="scale(1 -1)" stroke-linecap="round" stroke-linejoin="round" fill="none">
    <ellipse cx="0" cy="0.03" rx="1.3" ry="0.12" fill="#22264d" opacity="0.12"/>
    <g fill="#98dcc3"><ellipse cx="-0.36" cy="0.25" rx="0.34" ry="0.25"/><ellipse cx="0.36" cy="0.25" rx="0.34" ry="0.25"/></g>
    <g data-id="body">
      <g data-part="belly"><ellipse cx="0" cy="0.86" rx="0.71" ry="0.56" fill="#a8e6cf"/><circle cx="0" cy="0.9" r="0.18" fill="#ffd447"/></g>
      <g data-id="head" data-part="head">
        <path d="M0 3.45 Q0.03 3.93 0.5 3.94" stroke="#35b5ac" stroke-width="0.15"/>
        <circle cx="0.6" cy="3.94" r="0.22" fill="#ffd447"/>
        <g fill="#35b5ac"><ellipse cx="-1.5" cy="2.32" rx="0.27" ry="0.45"/><ellipse cx="1.5" cy="2.32" rx="0.27" ry="0.45"/></g>
        <ellipse cx="0" cy="2.35" rx="1.5" ry="1.17" fill="#a8e6cf"/>
        <rect x="-1.2" y="1.51" width="2.4" height="1.68" rx="0.95" ry="0.78" fill="#22264d"/>
        <g fill="#ff8a80"><circle cx="-0.83" cy="2.08" r="0.145"/><circle cx="0.83" cy="2.08" r="0.145"/></g>
        <g data-id="eyeL"></g><g data-id="eyeR"></g>
        <path data-id="mouth" fill="#c9505f"/><path data-id="tongue" fill="#ff8a80"/>
      </g>
      <g fill="#98dcc3"><ellipse data-id="armL" cx="0" cy="-0.36" rx="0.235" ry="0.43"/><ellipse data-id="armR" cx="0" cy="-0.36" rx="0.235" ry="0.43"/></g>
    </g>
    <g data-id="question" stroke="#ffd447" stroke-width="0.09"><path d="M1.6 3.7 Q1.7 3.95 1.85 3.78 Q1.9 3.65 1.73 3.52 V3.45 M1.73 3.3 V3.3"/></g>
  </g>
</svg>`;

const EYE_MARKS = {
  happy: "M-0.17 -0.05 Q0 0.21 0.17 -0.05",
  sleep: "M-0.17 0.05 Q0 -0.21 0.17 0.05",
  squint: "M-0.13 0.12 L0.13 0 L-0.13 -0.12",
  wink: "M-0.17 0.12 L0.17 0 L-0.17 -0.12",
};

function createFallback(container, animator, { onTap }) {
  container.insertAdjacentHTML("beforeend", FALLBACK_SVG);
  const svg = container.lastElementChild;
  const part = (id) => svg.querySelector(`[data-id="${id}"]`);
  const degrees = (radians) => (radians * 180) / Math.PI;

  function eyeWhite(lid, side) {
    const points = [];
    for (let i = 0; i < 48; i++) {
      const x = 0.31 * Math.cos((i / 24) * Math.PI), y = 0.38 * Math.sin((i / 24) * Math.PI);
      points.push(`${x.toFixed(3)} ${Math.min(y, eyelidY(lid, x * side)).toFixed(3)}`);
    }
    return `M${points.join("L")}Z`;
  }

  function eye(p, side) {
    const mode = p.eyes === "wink" && side < 0 ? "open" : p.eyes;
    const onlyMark = mode === "sleep" || mode === "wink";
    let drawing = onlyMark ? "" : `<path d="${eyeWhite(p.lid, side)}" fill="#fff5e4"/>`;
    if (mode === "open") {
      drawing += `<ellipse cx="${p.lookX * 0.15}" cy="${p.lookY * 0.19}" rx="0.1" ry="0.125" fill="#3985d7"/>`;
    } else {
      drawing += `<path d="${EYE_MARKS[mode]}" stroke="${onlyMark ? "#fff5e4" : "#22264d"}" stroke-width="0.07"
        ${side > 0 ? 'transform="scale(-1 1)"' : ""}/>`;
    }
    if (p.brow > 0) {
      drawing += `<path d="M-0.13 0.47 Q0 0.52 0.13 0.47" stroke="#fff5e4" stroke-width="0.05" transform="rotate(${-side * 17})"/>`;
    }
    const element = part(side < 0 ? "eyeL" : "eyeR");
    element.setAttribute("transform", `translate(${side * 0.37} 2.48) scale(${p.eyeSize})`);
    element.innerHTML = drawing;
  }

  function outline(columns, upper, lower) {
    const point = (x, y) => `${x.toFixed(3)} ${(1.99 + y).toFixed(3)}`;
    return `M${[...columns.map((c) => point(c.x, c[upper])), ...[...columns].reverse().map((c) => point(c.x, c[lower]))].join("L")}Z`;
  }

  function refresh() {
    const p = animator.settle();
    part("body").setAttribute("transform", `translate(0 ${p.bodyY})`);
    part("head").setAttribute("transform", `rotate(${degrees(p.headRoll)} 0 1.35)`);
    for (const [id, side, x, y] of [["armL", -1, p.armLx, p.armLy], ["armR", 1, p.armRx, p.armRy]]) {
      part(id).setAttribute("transform", `translate(${side * 0.56} 1.08) rotate(${degrees(Math.atan2(y, x)) + 90})`);
    }
    eye(p, -1);
    eye(p, 1);
    const columns = mouthColumns(p);
    part("mouth").setAttribute("d", outline(columns, "top", "bottom"));
    part("tongue").setAttribute("d", p.mouthOpen > 0.06 ? outline(columns, "tongue", "bottom") : "");
    part("question").style.display = p.question > 0 ? "" : "none";
  }

  const tap = (event) => {
    const touched = event.target.closest("[data-part]");
    if (touched) onTap(touched.dataset.part);
  };
  svg.addEventListener("click", tap);
  refresh();
  return { refresh, dispose() { svg.remove(); } };
}
