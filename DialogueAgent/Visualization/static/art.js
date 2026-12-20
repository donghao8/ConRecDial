// Original miniature prints. Only fixed paths and colours enter the markup.
const ink = '#101738', paper = '#fff1c9';
const path = (fill, d) => `<path fill="${fill}" d="${d}"/>`;
const disc = (fill, x, y, r) => `<circle fill="${fill}" cx="${x}" cy="${y}" r="${r}"/>`;
const line = (color, width, d) => `<path fill="none" stroke="${color}" stroke-width="${width}" stroke-linejoin="round" d="${d}"/>`;
const stars = (points) => points.map(([x,y,r]) => disc(paper,x,y,r)).join('');

function newYork() {
  const red = '#ff572f', gold = '#ffa94d';
  return path(ink, 'M0 0H80V108H0Z')
    // Hand-lettered JAMMIN’ / NEW YORK
    + path(paper, 'M5 6h10v13l-3 3H7l-3-3v-4h4v3h3V9H5ZM16 22l3-16h6l3 16h-4l-.4-3h-3.3l-.4 3ZM21 16h2l-1-7Z M29 22V6h4l2 6 2-6h4v16h-3.5v-9L35 19l-2.5-6v9ZM43 22V6h4l2 6 2-6h4v16h-3.5v-9L49 19l-2.5-6v9ZM57 6h4v16h-4ZM63 22V6h3l3.5 8V6H73v16h-3l-3.5-8v8ZM75 6h3l-1 6h-2Z')
    + line(gold, 1.45, 'M13 31v-6l4 6v-6m7 1h-4v4.5h4M20 28h3m3-3 1 6 2-5 2 5 1-6m7 0 2.5 3.5L44 25m-2.5 3.5V31M46 25.7h4v4.7h-4Z M53 31v-5.3h4v2.6h-4m2 0 3 2.7m2-6v6m.4-2.3 4-3.4m-3 2.5 3 3.2')
    + path(gold,'M3 27h7v2H3zm65 0h9v2h-9z')
    + disc(red,40,70,35) + path(gold,'M7 59h66l1 3H6ZM5 66h70v4H5Zm0 9h70v11H9Z')
    + stars([[6,43,1],[23,36,.8],[71,47,.9],[59,35,1],[75,38,.65]])
    + path(ink, 'M0 59h6v9h3V55h3v-6h2l2-11 2 11h2v6h3v11h4v-8h4v21h18V66h5V55h3v-5h2l1-7 1 7h2v5h3v11h5v-9h9v51H0Z')
    + line(gold,1.3,'M13 58v7m4-10v11m-4 5v2m-8 0v4m14-6v4m42-17v8m-4-8v4m17 0v8m-5 2v2m-13-5v3M7 81v2m13-3v3m51-5v4')
    + `<g transform="rotate(13 41 62)">`
    + line(paper,2.2,'M41 74v36M29 58v5a12 12 0 0 0 24 0v-5')
    + path(ink,'M31 53a10 10 0 1 1 20 0v8a10 10 0 1 1-20 0Z')
    + path(paper,'M33 53a8 8 0 1 1 16 0v8a8 8 0 1 1-16 0Z')
    + line(ink,2,'M32 51h7m4 0h7m-18 4h7m4 0h7m-18 4h7m4 0h7m-18 4h7m4 0h7')
    + '</g>';
}

function cabin() {
  const wine = '#591d38', amber = '#ffc05b';
  return path(amber,'M0 0H80V108H0Z') + disc('#ed6b33',40,49,36)
    + line(paper,4.5,'M44 38a15 15 0 1 1-30 0 15 15 0 1 1 30 0Z')
    + line(wine,4.5,'M66 38a15 15 0 1 1-30 0 15 15 0 1 1 30 0Z')
    + line(paper,4.5,'M40 27.8A15 15 0 0 1 44 38')
    + path(paper,'M43 17l4-5h8l4 5-8 8ZM7 25l1-4 1 4 4 1-4 1-1 4-1-4-4-1Zm61 18 1-5 1 5 4 1-4 1-1 5-1-5-4-1Z')
    + path('#b43a32','M0 52l14 8 7-5 24 19 16-17 5 2 14-12v61H0Z')
    + path(wine,'M0 67l19 9 8-2 8 6 9-11 7 7 18-8 11-6v46H0Z')
    + path(amber,'M28 86l13-15 13 15h-4L41 76l-9 10Zm6 1h5v5h-5Zm9 0h4v5h-4Z');
}

function snowfall() {
  const pine = '#093e39';
  return path('#36776b','M0 0H80V108H0Z') + disc('#ffcd82',47,36,24)
    + path(paper,'M0 58l17-14 7 4L43 23l16 22 4-4 17 18v49H0Z')
    + path('#8dbfb0','M43 23l-3 15 6-2-13 32 26-23Z M0 61l17-17-4 23-13 8Z M63 41l-6 15 23 12v-9Z')
    + path(pine,'M0 93V82l8-15H2l10-19H7l11-26 10 26h-5l10 19h-7l10 16H20v6Zm51-21 10-17h-5l10-20 9 20h-4l9 18-8-1 8 11v5Z')
    + path('#d83823','M29 74l14-13h15l10 13H56v12H34V74Z')
    + path(paper,'M41 61h18l12 13H54ZM40 76h5v6h-5ZM0 100Q41 78 80 83v25H0Z')
    + path(pine,'M0 82Q47 84 80 108H0Z')
    + stars([[12,9,1],[25,17,1.6],[5,27,1],[67,9,1.2],[72,29,.9],[9,60,1.3],[18,48,.9],[21,79,1],[39,8,.8],[68,57,1.4]]);
}

function ice() {
  return path('#8ec6de','M0 0H80V108H0Z') + disc('#ffbf53',39,36,29)
    + path(paper,'M0 62l13-12 12 7 26-16 5 3 16-16 8 7v73H0Z')
    + path('#4b85af','M0 82l36-12 44-5v11l-42 5-21 9Z M31 93l41-6-20 6-26 4Z')
    + path(ink,'M16 78Q9 66 21 38C21 22 33 16 40 29l11 5-11 1q10 24-5 42l6 3H19l-6 3Zm33 10Q42 72 51 64q-1-12 10-8l2 3 8 3-8 1q6 10-1 23l5 3H48Z')
    + path(paper,'M36 35Q49 52 34 76H23Q39 60 36 35ZM58 66q9 7 3 20H50Z')
    + path('#ec7439','M33 31l3 3-7 13-4-10Z') + stars([[35,29,.9],[59,60,.8]]);
}

const palettes = [
  [ink,'#ec4e34',paper], ['#0b3c49','#35ae9c','#ffc467'],
  ['#493166','#d66667','#ffcb74'], ['#791e38','#ff8442',paper]
];
function prints(title) {
  let hash = 0;
  for (const char of title) hash = (Math.imul(hash,31) + char.charCodeAt(0)) >>> 0;
  const [dark, mid, light] = palettes[(hash >>> 4) % palettes.length];
  const bg = path(dark, 'M0 0H80V108H0Z');
  switch (hash % 4) {
    case 0: // Eclipse
      return bg + disc(mid,40,50,34) + disc(light,40,50,24) + disc(dark,47,44,21)
        + line(light,1.7,'M-6 79 86 29M-6 84 86 34') + stars([[9,12,1],[70,86,2],[29,92,1],[74,21,1]]);
    case 1: // Theatre
      return bg + path(mid,'M9 97V41a31 31 0 0 1 62 0v56Z')
        + path(dark,'M19 97V49a21 21 0 0 1 42 0v48Z')
        + path(light,'M29 76V55a11 11 0 0 1 22 0v21L80 108H0Z')
        + line(dark,2,'M17 82h46M9 89h62M1 98h78');
    case 2: // Night watch
      return bg + path(mid,'M0 82V52L80 3v30ZM0 94l80-49v12L0 106Z')
        + path(light,'M4 54Q40 8 76 54 40 100 4 54Z') + disc(dark,40,54,19)
        + disc(mid,40,54,10) + disc(light,46,48,5);
    default: // High tide
      return bg + disc(light,46,36,25) + path(mid,'M0 76Q13 30 51 31 21 67 80 66v42H0Z')
        + line(dark,3,'M-5 90Q15 55 46 74T90 74M-5 101Q15 66 46 85T90 85M-5 112Q15 77 46 96T90 96');
  }
}

export function cover(item) {
  const title = String(item?.title ?? '');
  const art = /jammin.*new york/i.test(title) ? newYork()
    : /why did i get married/i.test(title) ? cabin()
    : /grinch stole christmas/i.test(title) ? snowfall()
    : /march of the penguins/i.test(title) ? ice()
    : prints(title);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="100%" height="100%" viewBox="0 0 80 108" preserveAspectRatio="xMidYMid slice" overflow="hidden" aria-hidden="true">${art}</svg>`;
}
