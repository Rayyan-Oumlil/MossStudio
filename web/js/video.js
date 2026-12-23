// Video options (Wan 2.2 5B): duration and format radios. Sides are multiples of 32.
import { h } from './dom.js';

export const DURATIONS = [2, 3, 4];
export const VIDEO_FORMATS = [
  { label: '16:9', w: 832, h: 480 },
  { label: '9:16', w: 480, h: 832 },
  { label: '1:1', w: 640, h: 640 },
];

/** Renders the radios into the given containers and reports changes through callbacks. */
export function renderVideoOptions({ durations, formats, onDuration, onFormat }) {
  durations.replaceChildren(...DURATIONS.map((s, i) => h('div', { class: 'format' }, [
    h('input', { type: 'radio', name: 'duration', id: `dur${s}`, value: String(s), checked: i === 0 }),
    h('label', { for: `dur${s}` }, [`${s} s`]),
  ])));
  durations.onchange = (e) => onDuration(Number(e.target.value));

  const scale = 20 / 832;
  formats.replaceChildren(...VIDEO_FORMATS.map((f, i) => h('div', { class: 'format' }, [
    h('input', { type: 'radio', name: 'vformat', id: `vfmt${i}`, value: String(i), checked: i === 0 }),
    h('label', { for: `vfmt${i}` }, [h('i', { style: `width:${f.w * scale}px;height:${f.h * scale}px` }), f.label]),
  ])));
  formats.onchange = (e) => onFormat(VIDEO_FORMATS[Number(e.target.value)]);
}
