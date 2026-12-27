"""DeepTrace AI — run with streamlit run app2.py."""

import os
from html import escape
from pathlib import Path
from time import monotonic

import streamlit as st
from dotenv import load_dotenv
from openai import APIConnectionError, AuthenticationError, RateLimitError
from streamlit.components.v2 import component

load_dotenv()
st.set_page_config(page_title="DeepTrace AI", page_icon=":material/deployed_code:", layout="wide")

AGENTS = [
    ("Search", "search", "Search finds relevant web pages and collects source links."),
    ("Reader", "menu_book", "Reader opens the most relevant page and extracts its text."),
    ("Writer", "edit", "Writer combines the evidence into a report with citations."),
    ("Critic", "verified_user", "Critic reviews the report for gaps and unsupported claims."),
]

# The order matches the three rows of the illustration sheet.
TOPIC_ART = Path(__file__).with_name("deeptrace-topics.png")
TOPICS = [
    ("Technology", "How are AI agents changing software development?"),
    ("Finance", "How do geopolitical conflicts affect global stock markets?"),
    ("Environment", "What are the most promising alternatives to lithium batteries?"),
    ("Space", "What would it take to build a permanent base on the Moon?"),
    ("Health", "How is wearable technology changing preventive healthcare?"),
    ("Energy", "How much electricity do AI data centers need?"),
    ("Education", "What does the evidence say about AI tutors in classrooms?"),
    ("Economics", "How do interest rates influence housing affordability?"),
    ("Science", "How close are we to commercial fusion power?"),
]

# This component owns only the 3D scene. Dragging and inspecting an agent stay
# in the browser, so these gestures never rerun a research request.
SCENE_CSS = """
.scene {
    --ease-out: cubic-bezier(.23, 1, .32, 1);
    --accent: #ff995c;
    position: relative;
    width: 100%;
    aspect-ratio: 1.22;
    isolation: isolate;
    user-select: none;
    font: 14px 'Segoe UI', Arial, sans-serif;
}
canvas {
    display: block;
    width: 100%;
    height: 100%;
    cursor: grab;
    touch-action: pan-y pinch-zoom;
    outline-offset: -3px;
    border-radius: 20px;
}
canvas:active {cursor: grabbing}
button {
    font: inherit;
    display: inline-flex;
    color: #fff6ec;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    min-height: 44px;
    padding: 0;
    border: 0;
    background: transparent;
    touch-action: manipulation;
    -webkit-tap-highlight-color: transparent;
    transition: transform 160ms var(--ease-out);
}
button:focus-visible, canvas:focus-visible {outline: 2px solid #ffae76; outline-offset: 2px}
canvas:focus-visible {outline-offset: -3px}
.agent {position: absolute; transform: translate(-50%, -50%); white-space: nowrap}
.tag {
    display: flex;
    gap: 8px;
    align-items: center;
    padding: 8px 13px;
    border: 1px solid #ffffff32;
    border-radius: 8px;
    background: #1d1c19f2;
    box-shadow: inset 0 1px #ffffff08, 0 4px 12px #0005;
    transition: border-color 150ms ease, box-shadow 150ms ease, transform 160ms var(--ease-out);
    font-weight: 500;
}
.icon {
    color: var(--accent);
    font-family: 'Material Symbols Rounded';
    font-size: 19px;
    font-weight: normal;
    line-height: 1;
}
.agent[aria-pressed=true] .tag, .agent:active .tag {
    border-color: var(--accent);
    box-shadow: 0 0 16px color-mix(in srgb, var(--accent) 17%, transparent);
}
.controls {
    position: absolute;
    bottom: -12px;
    inset-inline: 4%;
    display: flex;
    align-items: center;
    justify-content: center;
    pointer-events: none;
    gap: 6px;
    font-size: 13px;
    min-height: 44px;
    color: #b6b0a6;
    text-align: center;
}
.controls button {pointer-events: auto; width: 44px; flex-shrink: 0; border-radius: 50%}
.controls button .icon {color: inherit; font-size: 18px}
.controls button:active {color: white}
@media (hover: hover) and (pointer: fine) {
    .agent:hover .tag {border-color: var(--accent)}
    .controls button:hover {color: #fff}
}
@media (prefers-reduced-motion: no-preference) {
    .agent:active .tag, .controls button:active {transform: scale(.97)}
}
@media (prefers-reduced-transparency: reduce), (prefers-contrast: more) {
    .tag {background: #161513; border-color: #a69e91}
}
@media (max-width: 960px) {
    .tag {font-size: 12px; padding: 7px 9px; gap: 5px}
    .icon {font-size: 16px}
    .controls {bottom: -26px; font-size: 12px; inset-inline: 0}
}
"""

SCENE_JS = """
export default function({parentElement, data}) {
    const scene = parentElement.querySelector('.scene');
    const canvas = scene.querySelector('canvas');
    const ctx = canvas.getContext('2d');
    const hint = scene.querySelector('output');
    const toggle = scene.querySelector('.playback');
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');
    const tau = Math.PI * 2;
    const palette = ['#ffbf80', '#ffe1b1', '#ff9460', '#ffa46e'];
    const positions = [[.16,.24], [.84,.19], [.86,.66], [.15,.70]];
    let selected = -1;
    let playing = !reduced.matches;
    let yaw = .15, pitch = -.23, clock = 0;
    let drag = null, speed = 0, frame = 0, lastTime = 0;
    let visible = true;
    const buttons = [...scene.querySelectorAll('.agent')];

    function select(index) {
        selected = index;
        buttons.forEach((button,i) => button.setAttribute('aria-pressed', i === index));
        hint.textContent = index < 0 ? 'Drag to rotate  ·  Select an agent' : data[index];
        hint.style.color = index < 0 ? '' : palette[index];
        requestDraw();
    }
    buttons.forEach((button,i) => {
        const [x,y] = positions[i];
        button.style.left = (100*x) + '%';
        button.style.top = (100*y) + '%';
        button.style.setProperty('--accent',palette[i]);
        button.onclick = () => select(selected === i ? -1 : i);
    });

    // Sample wavy latitude bands on a 3D shell, with a diffuse outer layer.
    // Use a stable seed so switching topics doesn't randomly rearrange the field.
    let seed = 421;
    function random() {
        seed = (1664525 * seed + 1013904223) >>> 0;
        return seed / 4294967296;
    }
    const points = [];
    const bands = 144;
    for (let row = 0; row < bands; row++) {
        const latitude = Math.PI * ((row + .5) / bands - .5);
        const count = Math.round(435 * Math.cos(latitude));
        for (let j = 0; j < count; j++) {
            const angle = tau * (j + .25 * random()) / count;
            const wave = Math.sin(3*angle + 4*latitude) + .6*Math.cos(5*angle - 3*latitude);
            const lat = latitude + .18 * wave * Math.cos(latitude);
            const fringe = random() < .17;
            const radius = 1 + .045*wave + .048*Math.sin(7*latitude - 2*angle)
                + (fringe ? (random()-.38)*.33 : random()*.009);
            const ring = radius * Math.cos(lat);
            const brightness = (fringe ? .3 : 1)*(.32 + random()**3)
                * (.85 + .4*Math.sin(row*.3 + 2*angle));
            points.push(ring*Math.cos(angle), radius*Math.sin(lat), ring*Math.sin(angle), brightness);
        }
    }
    const cloud = new Float32Array(points);
    const stars = Array.from({length: 350}, () => [random(), random(), random()]);
    const layer = document.createElement('canvas');
    const ink = layer.getContext('2d');
    let pixels;

    function resize() {
        const scale = Math.min(2, Math.max(1.5,window.devicePixelRatio));
        canvas.width = Math.min(1400, Math.round(canvas.clientWidth * scale));
        canvas.height = Math.round(canvas.width / 1.22);
        layer.width = layer.height = Math.round(canvas.height * .93);
        if (layer.width) pixels = ink.createImageData(layer.width,layer.height);
        requestDraw();
    }

    // Perspective projection with subpixel additive splats. Back-facing dots
    // dim with depth. A blurred pass below the sharp pass gives the field bloom.
    function renderCloud(cx,cy,radius) {
        const size = layer.width;
        const buffer = pixels.data;
        buffer.fill(0);
        const sy = Math.sin(yaw), cyaw = Math.cos(yaw);
        const sp = Math.sin(pitch), cp = Math.cos(pitch);
        const tilt = -.37, ct = Math.cos(tilt), st = Math.sin(tilt);
        for (let i = 0; i < cloud.length; i += 4) {
            const x = cloud[i]*cyaw + cloud[i+2]*sy;
            const z = cloud[i+2]*cyaw - cloud[i]*sy;
            const y = cloud[i+1]*cp - z*sp;
            const depth = z*cp + cloud[i+1]*sp;
            const scale = radius / (1 - depth*.15);
            const u = (x*ct - y*st)*scale;
            const v = (x*st + y*ct)*scale;
            const px = u + size/2, py = v + size/2;
            if (px < 0 || py < 0 || px >= size-1 || py >= size-1) continue;
            const ix = Math.floor(px), iy = Math.floor(py);
            const dx = px-ix, dy = py-iy;
            // A single light above the shell gives the ridges a pale gold
            // edge, falling through copper to a deep red on the far side.
            const heat = Math.max(0, Math.min(1, .46 + .28*depth - (.22*u + .5*v)/radius));
            const green = 48 + 120*heat*heat;
            const blue = 8 + 76*heat**4;
            const intensity = cloud[i+3] * (depth < -.12 ? .17 : 1.45 - depth*.53);
            for (let j=0; j<4; j++) {
                const weight = (j%2 ? dx : 1-dx)*(j>1 ? dy : 1-dy);
                const offset = 4*((iy+(j>>1))*size + ix + (j%2));
                const light = intensity * (.21 + weight*2.8);
                buffer[offset] += 310*light;
                buffer[offset+1] += green*light;
                buffer[offset+2] += blue*light;
                buffer[offset+3] = 255;
            }
        }
        ink.putImageData(pixels,0,0);
        ctx.save();
        ctx.globalCompositeOperation = 'lighter';
        ctx.filter = 'blur(7px)';
        ctx.globalAlpha = .78;
        ctx.drawImage(layer, cx-size/2,cy-size/2);
        ctx.filter = 'none';
        ctx.globalAlpha = 1;
        ctx.drawImage(layer, cx-size/2,cy-size/2);
        ctx.restore();
    }

    function beacon(x,y,color,r) {
        const glow = ctx.createRadialGradient(x,y,0,x,y,r);
        glow.addColorStop(0,'white');
        glow.addColorStop(.14,color);
        glow.addColorStop(.35,color+'66');
        glow.addColorStop(1,color+'00');
        ctx.fillStyle = glow;
        ctx.fillRect(x-r,y-r,2*r,2*r);
    }

    function draw(time) {
        frame = 0;
        if (!pixels || !visible || document.hidden) return;
        const dt = Math.min(.05, (time-lastTime)/1000);
        if (playing && !drag && dt < .03 && !speed) {
            requestDraw();
            return;
        }
        lastTime = time;
        if (!drag) {
            if (playing) {
                clock += dt;
                yaw += dt*.075;
            }
            yaw += speed*dt;
            speed *= Math.exp(-7*dt);
            if (Math.abs(speed)<.005) speed = 0;
        }
        const w = canvas.width, h = canvas.height;
        const cx = w*.5, cy = h*.464, radius = h*.342;
        ctx.clearRect(0,0,w,h);
        for (const [x,y,size] of stars) {
            ctx.fillStyle = 'rgba(255,216,176,'+ (.12+size*.46) +')';
            ctx.fillRect(x*w,y*h,size*2.3,size*2.3);
        }
        renderCloud(cx,cy,radius);
        // Elliptical orbital guides and points of light around the agent field.
        [ -.34, .66, -1.08 ].forEach((angle,i) => {
            ctx.save();
            ctx.translate(cx,cy);
            ctx.rotate(angle);
            const rx = radius*(1.56 - i*.105), ry = radius*(.57 + i*.12);
            ctx.beginPath();
            ctx.ellipse(0,0,rx,ry,0,0,tau);
            ctx.strokeStyle = ['#ffb57878','#f4dbb454','#e2ba954a'][i];
            ctx.lineWidth = w/1050;
            ctx.stroke();
            const t = clock*.19 + i*2.4 + .22;
            beacon(rx*Math.cos(t),ry*Math.sin(t),palette[i],radius*.06);
            ctx.restore();
        });
        positions.forEach(([x,y],i) => {
            const px = (x-.5)*w, py = (y-.464)*h;
            const scale = radius*.93 / Math.hypot(px,py);
            const endX = cx + px*scale, endY = cy + py*scale;
            ctx.beginPath();
            ctx.moveTo(cx+px,cy+py);
            ctx.lineTo(endX,endY);
            ctx.lineWidth = w/850;
            ctx.strokeStyle = palette[i]+(selected === i ? 'ff' : '90');
            ctx.stroke();
            beacon(endX,endY,palette[i],radius*(selected === i ? .2 : .075));
        });
        if (!drag && (playing || speed)) requestDraw();
    }

    function requestDraw() {
        if (!frame && visible && !document.hidden) frame = requestAnimationFrame(draw);
    }
    function playback(enabled) {
        playing = enabled;
        speed = 0;
        toggle.setAttribute('aria-label', playing ? 'Pause rotation' : 'Play rotation');
        toggle.querySelector('.icon').textContent = playing ? 'pause' : 'play_arrow';
        requestDraw();
    }

    canvas.onpointerdown = event => {
        if (!event.isPrimary || event.button !== 0) return;
        canvas.setPointerCapture(event.pointerId);
        drag = {x:event.clientX, y:event.clientY, pitch, yaw, last:event};
        speed = 0;
    };
    canvas.onpointermove = event => {
        if (!drag || event.pointerId !== drag.last.pointerId) return;
        const unit = 1 / (canvas.clientHeight*.342);
        yaw = drag.yaw + (event.clientX-drag.x)*unit;
        pitch = drag.pitch - (event.clientY-drag.y)*unit;
        const elapsed = Math.max(8, event.timeStamp-drag.last.timeStamp);
        speed = (event.clientX-drag.last.clientX)*unit*1000 / elapsed;
        drag.last = event;
        requestDraw();
    };
    canvas.onpointerup = canvas.onpointercancel = event => {
        if (!drag || event.pointerId !== drag.last.pointerId) return;
        if (event.type === 'pointercancel' || reduced.matches || event.timeStamp-drag.last.timeStamp>50) {
            speed = 0;
        }
        drag = null;
        requestDraw();
    };
    canvas.onkeydown = event => {
        if (event.key === 'ArrowLeft') yaw -= .2;
        else if (event.key === 'ArrowRight') yaw += .2;
        else if (event.key === 'ArrowUp') pitch += .2;
        else if (event.key === 'ArrowDown') pitch -= .2;
        else if (event.key === ' ') playback(!playing);
        else return;
        event.preventDefault();
        requestDraw();
    };
    scene.onkeydown = event => { if (event.key === 'Escape') select(-1); };
    toggle.onclick = () => playback(!playing);
    const motionChange = () => playback(!reduced.matches);
    const bounds = new ResizeObserver(resize);
    const visibility = new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        requestDraw();
    });
    bounds.observe(canvas);
    visibility.observe(canvas);
    document.addEventListener('visibilitychange',requestDraw);
    reduced.addEventListener('change',motionChange);
    playback(playing);
    select(-1);
    return () => {
        cancelAnimationFrame(frame);
        bounds.disconnect();
        visibility.disconnect();
        document.removeEventListener('visibilitychange',requestDraw);
        reduced.removeEventListener('change',motionChange);
    };
}
"""


def agent_scene():
    buttons = "".join(
        f'<button class="agent"><span class="tag"><span class="icon" aria-hidden="true">{icon}</span>{name}</span></button>'
        for name, icon, _ in AGENTS
    )
    scene = component(
        "agent_sphere",
        html=f"""
        <div class="scene">
            <canvas tabindex="0" aria-label="3D agent sphere. Drag or use arrow keys to rotate. Space toggles rotation."></canvas>
            {buttons}
            <div class="controls">
                <output aria-live="polite"></output>
                <button class="playback"><span class="icon" aria-hidden="true"></span></button>
            </div>
        </div>""",
        css=SCENE_CSS,
        js=SCENE_JS,
    )
    scene(key="sphere", data=[description for _, _, description in AGENTS])


STYLE = """
<style>
:root {
    --paper: #f8f5ed;
    --copy: #e3dfd7;
    --muted: #b6b2aa;
    --graphite: #10100f;
    --surface: #191918;
    --raised: #222220;
    --line: #363633;
    --edge: #55534e;
    --accent: #ff7039;
    --highlight: #ff9a65;
    --on-accent: #200e06;
    --ease-out: cubic-bezier(.23,1,.32,1);
    --ui: "Segoe UI", Arial, sans-serif;
}
.stApp {
    color: var(--paper);
    color-scheme: dark;
    background: var(--graphite);
    accent-color: var(--accent);
    font-family: var(--ui);
}
.stApp:has(.st-key-visual)::before {
    content:"";
    position: absolute;
    inset: 0;
    background-image: radial-gradient(#ffe2b826 .9px, transparent 1px);
    background-size: 22px 22px;
    mask-image: radial-gradient(ellipse 58% 55% at 80% 36%, #000, transparent);
    pointer-events: none;
}
[data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu {display:none}
.stApp [data-testid="stMainBlockContainer"] {
    max-width: 1580px;
    padding: env(safe-area-inset-top,0) 6% max(38px, env(safe-area-inset-bottom,0));
}
.stApp [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {gap: 0}
.stApp :is(h1,h2,h3,p,textarea,button) {font-family: var(--ui)}
.stApp button {
    background: var(--surface);
    border: 1px solid var(--line);
    border-radius: 8px;
    color: var(--paper);
    padding: 10px 16px;
    min-height: 44px;
    touch-action: manipulation;
    user-select: none;
    -webkit-tap-highlight-color: transparent;
    transition: border-color 150ms ease, background-color 150ms ease, transform 160ms var(--ease-out);
}
.stApp button p {font-size: 14px; font-weight: 500}
.stApp button [data-testid="stIconMaterial"] {font-size: 19px}
.stApp button:enabled:focus-visible {outline: 2px solid var(--highlight); outline-offset: 3px; box-shadow:none}
.stApp .st-key-bar button:disabled {color:var(--muted); background:transparent; border-color:var(--line)}
.stApp .st-key-bar {
    min-height: 82px;
    border-bottom: 1px solid var(--line);
}
.brand {
    display: flex;
    align-items: center;
    gap: 13px;
    font: 650 24px/1 var(--ui);
    letter-spacing: -1px;
    color: var(--paper);
}
.brand b {font-weight: 650; color: var(--accent)}
.mark {
    width: 35px;
    height: 32px;
    border-radius: 2px 50% 50% 2px;
    background: repeating-linear-gradient(var(--accent) 0 4px,transparent 4px 5.6px);
    mask-image: radial-gradient(circle at 42% 50%,transparent 29%,#000 31%);
}
.stApp :is(.st-key-guide,.st-key-shuffle) button {
    color: var(--copy);
    background: transparent;
    border-color: transparent;
    padding-inline: 9px;
}
.stApp .st-key-banner {
    align-items: center;
    padding-block: clamp(20px,4vh,64px) clamp(20px,3vh,54px);
    gap: 2.5%;
}
.stApp .st-key-visual {
    background: radial-gradient(ellipse closest-side at 50% 46%,#b53c1038,transparent);
    min-width: 0;
}
.intro .eyebrow {
    display: flex;
    align-items: center;
    gap: 11px;
    font: 500 12px/1.5 Consolas, monospace;
    letter-spacing: .13em;
    color: var(--muted);
}
.eyebrow::before {
    content:"";
    width: 24px;
    height: 12px;
    background: repeating-linear-gradient(115deg, var(--accent) 0 2px, transparent 2px 5px);
}
.stApp .intro h1 {
    margin: 18px 0 0;
    padding: 0;
    color: var(--paper);
    font: 600 clamp(46px,5.05vw,81px)/1.08 var(--ui);
    letter-spacing: -.06em;
}
.intro h1 span {color: var(--accent)}
.stApp .intro p {
    color: var(--muted);
    font-size: clamp(16px,1.22vw,19px);
    line-height: 1.6;
    max-width: 460px;
    margin: 20px 0 27px;
    text-wrap: pretty;
}
.stApp .st-key-composer {
    border-radius: 14px;
    padding: 16px 16px 15px 20px;
    border: 1px solid var(--edge);
    background: #1f1f1d;
    box-shadow: 0 8px 22px #0002, inset 0 1px #ffffff06;
    gap: 6px;
}
.stApp .st-key-composer:focus-within {
    border-color: var(--accent);
    box-shadow: 0 0 0 3px #ff76321f;
}
.stApp .st-key-composer :is([data-testid="stTextAreaRootElement"],textarea) {
    background: transparent;
    box-shadow: none;
    border: 0;
    color: var(--paper);
}
.stApp .st-key-composer textarea {
    font-size: 17px;
    padding: 3px 0;
    caret-color: var(--accent);
    resize: none;
}
.stApp .st-key-composer textarea::placeholder {color: #aaa69e; opacity:1}
.stApp .st-key-model p {font-size: 13px; color: var(--copy)}
.stApp .st-key-model [role="img"] {color:var(--muted); font-size: 17px; margin-right:3px}
.stApp .st-key-launch button, .stApp .st-key-export button {
    background: var(--accent);
    color: var(--on-accent);
    border-color: transparent;
    box-shadow: inset 0 1px #ffffff30, 0 2px 3px #0002;
    font-weight: 600;
    padding: 12px 19px;
    gap: 10px;
}
.stApp .st-key-launch button p {font-weight: 600; font-size: 15px}
.stApp .st-key-suggest {margin-top: 8px; margin-bottom: 10px}
.stApp .st-key-suggest h2 {margin: 0; padding:0; color:var(--paper); font-size:19px; font-weight:600; letter-spacing:-.035em}
.stApp .st-key-cardrow {align-items:stretch}
.stApp .st-key-cardrow > * {flex: 1 1 0; min-width:0}
.stApp .st-key-cardrow .stButton {height:100%}
.stApp .st-key-cardrow [class*="st-key-tile"] {
    --art-size: clamp(76px, 7vw, 114px);
    height:100%;
    position:relative;
    isolation:isolate;
}
.stApp .st-key-cardrow [data-testid="stElementContainer"]:has(.stButton) {flex: 1}
.stApp .st-key-cardrow button {
    display: flex;
    align-items: center;
    text-align: left;
    justify-content: flex-start;
    position: relative;
    background: var(--surface);
    border-radius: 10px;
    padding: 20px calc(var(--art-size) + 23px) 20px 22px;
    min-height: 146px;
    height: 100%;
}
/* Each cell shows one ninth of the same browser-cached asset. */
.stApp .st-key-cardrow [data-testid="stElementContainer"]:has(.stImage) button {display:none}
.stApp .st-key-cardrow [data-testid="stElementContainer"]:has(.stImage) {
    position: absolute;
    width: var(--art-size);
    height: var(--art-size);
    top: 50%;
    right: 12px;
    transform: translateY(-50%);
    overflow: hidden;
    pointer-events: none;
    mix-blend-mode: screen;
    opacity: .86;
    transition: opacity 150ms ease;
}
.stApp .st-key-cardrow .stImage img {
    /* Streamlit sets width and max-width inline. */
    min-width: 300%;
    transform: translate(var(--col,0%),var(--row,0%));
}
.st-key-cardrow > :nth-child(2) {--col:-33.3333%}
.st-key-cardrow > :nth-child(3) {--col:-66.6667%}
.st-key-tile3, .st-key-tile4, .st-key-tile5 {--row:-33.3333%}
.st-key-tile6, .st-key-tile7, .st-key-tile8 {--row:-66.6667%}
.stApp .st-key-cardrow button p {
    font-size: clamp(15px, 1.13vw,17px);
    line-height: 1.45;
    font-weight: 400;
    color: var(--paper);
    text-align: left;
    text-wrap: pretty;
}
.stApp .st-key-cardrow button strong {
    display: flex;
    align-items: center;
    gap: 7px;
    color: #efb48e;
    margin-bottom: 11px;
    font: 500 12px/1.35 Consolas, monospace;
    text-transform: uppercase;
    letter-spacing: .09em;
}
.stApp .st-key-cardrow button strong::after {content:"↗"; color: var(--accent); font: 16px/1 var(--ui)}
.stApp .st-key-cardrow button br {display:none}
.stApp .st-key-running {overflow-wrap: anywhere; padding: 24px 0}
.stApp .st-key-running h2 {color: var(--paper); margin:0; padding: 0; font-size: clamp(32px,3.6vw,60px); letter-spacing: -.05em}
.stApp .st-key-running p {font-size: 18px; color: var(--copy)}
.st-key-banner:has(.st-key-running) :is(.st-key-composer, .stAlert),
.stApp:has(.st-key-running) :is(.st-key-suggest,.st-key-cardrow) {display:none}
.stApp .st-key-results {
    max-width: 900px;
    margin: 36px auto;
    overflow-wrap: anywhere;
}
.stApp .st-key-results :is(h1,h2,h3,h4,h5,h6) {color: var(--paper); letter-spacing: -.035em}
.stApp .st-key-results h1 {font-size: 38px}
.stApp .st-key-results h2 {font-size: 27px}
.stApp .st-key-results h3 {font-size: 21px}
.stApp .st-key-results :is(td,th) {border-color: var(--edge); color: var(--copy)}
.stApp .st-key-results :is(th,pre,code) {background:var(--raised); color: var(--paper)}
.stApp .st-key-results :is(p,li) {color: var(--copy); line-height: 1.7}
.stApp .st-key-results button p {color: inherit}
.stApp .st-key-results a {color: var(--highlight)}
.stApp .st-key-results .query {color: var(--muted); margin: 12px 0 8px}
.stApp .st-key-results [role="tab"][aria-selected=true] p {color: var(--highlight)}
.stApp .st-key-results [role="tab"] .react-aria-SelectionIndicator {background: var(--accent)}
.stApp [data-testid="stAlert"] {margin-top: 12px}
.stApp [data-testid="stAlert"] > div, .stApp [data-testid="stAlert"] [role="alert"] {
    background: #351d16;
    border-radius: 12px;
}
.stApp [data-testid="stAlert"] p {color: #ffc6aa}
[data-testid="stDialog"] {background: #080705bd; backdrop-filter: blur(5px)}
[data-testid="stDialog"] [role="dialog"] {
    background: var(--surface);
    border: 1px solid var(--edge);
    color: var(--copy);
    font-family: var(--ui);
}
[data-testid="stDialog"] :is(h2,h3,p,button) {color: var(--paper); font-family: var(--ui)}
[data-testid="stDialog"] [data-testid="stCaptionContainer"] p {color:var(--muted)}
[data-testid="stDialog"] [role="img"] {color: var(--highlight)}
[data-testid="stDialog"] .stButton button {
    background: var(--raised);
    border-color: var(--line);
    text-align:left;
    justify-content:flex-start;
    overflow-wrap:anywhere;
}
@media (hover: hover) and (pointer: fine) {
    .stApp button:enabled:hover {border-color: var(--edge); background-color: var(--raised); color: var(--paper)}
    .stApp :is(.st-key-launch,.st-key-export) button:enabled:hover {
        background: var(--highlight);
        color: var(--on-accent);
        border-color: transparent;
    }
    .stApp .st-key-cardrow button:hover strong {color:var(--highlight)}
    .stApp .st-key-cardrow [class*="st-key-tile"]:hover [data-testid="stElementContainer"]:has(.stImage) {opacity:1}
    [data-testid="stDialog"] .stButton button:hover {border-color:var(--highlight)}
}
@media (prefers-reduced-motion: no-preference) {
    .stApp button:enabled:active {transform: scale(.97)}
}
@media (min-width: 801px) and (max-height: 820px) {
    .stApp .st-key-bar {min-height: 68px}
    .stApp .st-key-banner {padding-block: 14px 10px}
    .stApp .st-key-visual {max-width: 72vh; margin:auto}
    .stApp .intro h1 {font-size: clamp(44px, 4.8vw, 64px); margin-top: 10px}
    .stApp .intro p {margin: 12px 0 18px}
    .stApp .st-key-composer {padding:12px 16px}
    .stApp .st-key-suggest {margin: 0 0 5px}
    .stApp .st-key-cardrow button {min-height: 119px; padding-block: 15px; padding-left: 19px}
    .stApp .st-key-cardrow button strong {margin-bottom: 6px}
}
@media (max-width:1100px) {
    .stApp [data-testid="stMainBlockContainer"] {padding-inline: 4%}
    .stApp .st-key-cardrow button {padding-left:16px}
    .stApp .st-key-cardrow [class*="st-key-tile"] {--art-size: 64px}
    .stApp .st-key-web {display:none}
}
@media (max-width:800px) {
    .stApp .st-key-bar {min-height: 70px; gap: 5px}
    .brand {font-size:20px; gap:9px}
    .mark {width:28px; height:26px}
    .stApp .st-key-banner {flex-direction: column; align-items: stretch; padding-top: 35px; gap: 14px}
    .stApp .st-key-banner > * {flex: none; width: 100%; min-width:0}
    .stApp .st-key-visual {max-width: 520px; margin: auto}
    .stApp .intro h1 {font-size: clamp(40px, 8.5vw,60px)}
    .stApp .intro p {margin: 15px 0 20px}
    .stApp .st-key-cardrow {flex-direction: column; gap:12px}
    .stApp .st-key-cardrow > * {width:100%;flex:none}
    .stApp .st-key-cardrow [class*="st-key-tile"] {--art-size: 80px}
    .stApp .st-key-cardrow button {min-height:108px}
    .stApp .st-key-composer {padding: 12px 14px}
    .stApp .st-key-launch button {padding: 10px 13px}
    .stApp .st-key-launch button p {font-size: 14px}
    .stApp .st-key-results h1 {font-size: 30px}
    .stApp .st-key-results h2 {font-size: 24px}
}
@media (max-width:540px) {
    .stApp .st-key-guide button [data-testid="stMarkdownContainer"] {
        position:absolute;
        width:1px;
        height:1px;
        overflow:hidden;
        clip-path: inset(50%);
    }
    .stApp .st-key-guide button {width: 44px}
    .stApp .st-key-bar button {padding: 9px}
    .stApp .st-key-suggest h2 {font-size:17px}
    .stApp .st-key-visual {margin-top: 10px}
    .stApp .intro .eyebrow {font-size:11px}
    .stApp .intro h1 {margin-top:11px}
    .stApp .st-key-model p {font-size:12px}
    .stApp .st-key-results button {padding:8px}
}
</style>
"""


@st.dialog("How DeepTrace AI works")
def guide():
    for name, icon, description in AGENTS:
        st.markdown(f":material/{icon}: **{name}**{description.removeprefix(name)}")
    st.caption("Start research runs all four stages using your OpenAI and Tavily accounts.")


@st.dialog("Research history")
def history():
    reports = st.session_state.reports
    if not reports:
        st.write(
            "Completed research will appear here. Download a report to keep it after this session."
        )
        return
    st.caption("From this session · newest first")
    for index in reversed(range(len(reports))):
        if st.button(
            reports[index]["topic"],
            key=f"report{index}",
            icon=":material/article:",
            width="stretch",
        ):
            st.session_state.active = index
            st.rerun()


def fill_topic(topic: str):
    st.session_state.question = topic
    st.session_state.focus_question = True
    st.session_state.error = ""
    st.session_state.active = None


def submit():
    question = st.session_state.question.strip()
    missing = [k for k in ("OPENAI_MODEL", "OPENAI_API_KEY", "TAVILY_API_KEY") if not os.getenv(k)]
    if not question:
        st.session_state.error = "Enter a question or select a suggested topic."
    elif missing:
        st.session_state.error = f"Set {', '.join(missing)} in .env and restart the app."
    else:
        st.session_state.error = ""
        st.session_state.pending = question


def run(question: str):
    started = monotonic()
    with st.spinner("Searching, reading, writing and reviewing…", show_time=True):
        try:
            from pipeline import run_research_pipeline

            result = run_research_pipeline(question)
        except RateLimitError:
            st.session_state.error = (
                "OpenAI reached a usage limit. Check your quota or retry shortly."
            )
        except AuthenticationError:
            st.session_state.error = (
                "OpenAI rejected the API key. Check OPENAI_API_KEY and restart."
            )
        except APIConnectionError:
            st.session_state.error = "Couldn’t reach OpenAI. Check your connection and try again."
        except Exception as exc:
            # Raw service errors may contain credentials or private research material.
            st.session_state.error = (
                f"Research stopped ({type(exc).__name__}). Check your service settings and retry."
            )
        else:
            reports = st.session_state.reports
            reports.append({"topic": question, "seconds": round(monotonic() - started), **result})
            st.session_state.active = len(reports) - 1
    st.session_state.pending = None
    if st.session_state.error:
        st.session_state.question = question
    st.rerun()


def composer():
    st.html("""
        <div class="intro">
            <div class="eyebrow">MULTI-AGENT RESEARCH</div>
            <h1>What should we<br>investigate<span>?</span></h1>
            <p>Four AI agents search the web, analyze sources, write a report and review the findings.</p>
        </div>
    """)
    with st.container(key="composer"):
        st.text_area(
            "Research question",
            key="question",
            height=80,
            label_visibility="collapsed",
            placeholder="Ask a question or describe a research topic…",
            on_change="ignore",
        )
        with st.container(horizontal=True, vertical_alignment="center", wrap=False):
            with st.container(
                key="model", horizontal=True, vertical_alignment="center", wrap=False
            ):
                model = os.getenv("OPENAI_MODEL", "OpenAI").replace("gpt-", "GPT-")
                st.markdown(f":material/memory: {model}", width="content")
                with st.container(key="web", width="content"):
                    st.markdown(":material/language: Web search")
            st.button(
                "Start research",
                key="launch",
                type="primary",
                icon=":material/arrow_forward:",
                icon_position="right",
                on_click=submit,
            )
    if st.session_state.error:
        st.error(st.session_state.error)


def suggestions():
    with st.container(key="suggest", horizontal=True, vertical_alignment="center", wrap=False):
        st.html("<h2>Suggested topics</h2>")
        if st.button("Shuffle", key="shuffle", icon=":material/shuffle:"):
            st.session_state.offset = (st.session_state.offset + 3) % len(TOPICS)
    start = st.session_state.offset
    with st.container(key="cardrow", horizontal=True, wrap=False):
        for i, (name, question) in enumerate(TOPICS[start : start + 3]):
            with st.container(key=f"tile{start+i}", gap=None):
                st.button(
                    f"**{name}**  \n{question}",
                    key=f"prompt{i}",
                    width="stretch",
                    on_click=fill_topic,
                    args=(question,),
                )
                st.image(str(TOPIC_ART), width="stretch", alt="")


def report(entry):
    with st.container(key="results"):
        with st.container(horizontal=True, horizontal_alignment="distribute"):
            st.button("New research", icon=":material/add:", on_click=fill_topic, args=("",))
            st.download_button(
                "Download report",
                entry["report"],
                file_name="deeptrace-report.md",
                mime="text/markdown",
                icon=":material/download:",
                key="export",
                on_click="ignore",
            )
        st.html(f'<p class="query">{escape(entry["topic"])} · {entry["seconds"]}s</p>')
        tabs = st.tabs(["Report", "Review", "Search results", "Reader notes"])
        for tab, field in zip(tabs, ("report", "feedback", "search_results", "scraped_content")):
            with tab:
                st.markdown(entry[field])


def main():
    state = st.session_state
    state.setdefault("reports", [])
    state.setdefault("active", None)
    state.setdefault("pending", None)
    state.setdefault("error", "")
    state.setdefault("offset", 0)
    st.html(STYLE)

    busy = bool(state.pending)
    with st.container(key="bar", horizontal=True, vertical_alignment="center", wrap=False):
        st.html("""
            <div class="brand">
                <span class="mark" aria-hidden="true"></span>
                <span>DeepTrace <b>AI</b></span>
            </div>
        """)
        if st.button("How it works", icon=":material/help_outline:", key="guide", disabled=busy):
            guide()
        if st.button("History", icon=":material/history:", disabled=busy):
            history()

    if state.active is not None:
        report(state.reports[state.active])
        return

    progress = None
    with st.container(key="banner", horizontal=True, wrap=False, vertical_alignment="center"):
        with st.container(key="entry", gap=None):
            if busy:
                with st.container(key="running"):
                    st.html(f"<h2>Research in progress</h2><p>{escape(state.pending)}</p>")
                    progress = st.empty()
            else:
                composer()
        with st.container(key="visual"):
            agent_scene()
    if progress is not None:
        with progress.container():
            run(state.pending)
    else:
        suggestions()
        # Return to the editor even on consecutive card clicks. Streamlit
        # skips identical HTML, so give each focus request a distinct ID.
        if state.pop("focus_question", False):
            st.html(
                f'<script data-focus="{monotonic()}">'
                """
                    requestAnimationFrame(() => {
                        const input = document.querySelector('.st-key-question textarea');
                        input?.focus({preventScroll:true});
                        input?.closest('.st-key-entry')?.scrollIntoView({block:'nearest'});
                    });
                </script>
            """,
                unsafe_allow_javascript=True,
            )


if __name__ == "__main__":
    main()
