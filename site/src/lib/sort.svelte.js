// Column sorting for tables: a header click sorts ascending, a second descending, a third restores the table's own order.
const coll = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });

export class Sort {
  key = $state(null);
  dir = $state(1);

  toggle(k) {
    if (this.key !== k) { this.key = k; this.dir = 1; }
    else if (this.dir === 1) this.dir = -1;
    else { this.key = null; this.dir = 1; }
  }

  // rows in the chosen order; `by` maps column keys to a value getter. Blanks always go last; ties keep the default order.
  apply(rows, by) {
    const get = this.key && by[this.key];
    if (!get) return rows;
    const blank = (v) => v == null || v === '';
    return rows.map((r, i) => [r, get(r), i]).sort(([, a, i], [, b, j]) => {
      if (blank(a) || blank(b)) return blank(a) - blank(b) || i - j;
      const c = typeof a === 'number' && typeof b === 'number' ? a - b : coll.compare(String(a), String(b));
      return c * this.dir || i - j;
    }).map(([r]) => r);
  }
}
