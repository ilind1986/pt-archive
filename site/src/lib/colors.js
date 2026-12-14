// Names for colour combinations: guilds (2), shards and wedges (3), and the rest.
const NAMES = {
  W: 'Mono-White', U: 'Mono-Blue', B: 'Mono-Black', R: 'Mono-Red', G: 'Mono-Green',
  WU: 'Azorius', UB: 'Dimir', BR: 'Rakdos', RG: 'Gruul', WG: 'Selesnya',
  WB: 'Orzhov', UR: 'Izzet', BG: 'Golgari', WR: 'Boros', UG: 'Simic',
  WUG: 'Bant', WUB: 'Esper', UBR: 'Grixis', BRG: 'Jund', WRG: 'Naya',
  WBG: 'Abzan', WUR: 'Jeskai', UBG: 'Sultai', WBR: 'Mardu', URG: 'Temur',
  UBRG: 'Glint (four-colour)', WBRG: 'Dune (four-colour)', WURG: 'Ink (four-colour)', WUBG: 'Witch (four-colour)', WUBR: 'Yore (four-colour)',
  WUBRG: 'Five-colour',
};
export const colorName = (c) => (c ? NAMES[c] ?? c : 'Colourless');
export const cost = (c) => [...(c || '')].map((x) => `{${x}}`).join('');
