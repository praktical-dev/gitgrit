let asked = 0;

// A question in the tour's card: one choice out of a few, and a comment. Both may be left empty.
export class TourQuestion {
  // `choices`: [{ value, label }]. `ends`: what the first and the last choice of a scale mean.
  // `commentLater`: the comment appears once something is chosen.
  constructor({ name, question, choices, ends, comment, commentLater }) {
    asked += 1;
    this.name = name;
    this.element = document.createElement('div');
    this.element.className = 'gg-tour-question';
    this.element.append(this._choices(question, choices, ends), this._comment(comment, commentLater));
  }

  get values() {
    const chosen = this.element.querySelector('input:checked');
    return { [this.name]: chosen ? chosen.value : '', comment: this.element.querySelector('textarea').value };
  }

  _choices(question, choices, ends) {
    const set = document.createElement('fieldset');
    const legend = document.createElement('legend');
    legend.textContent = question;
    const row = document.createElement('div');
    row.className = ends ? 'gg-tour-scale' : 'gg-tour-choices';
    row.append(...choices.map(({ value, label }) => {
      const choice = document.createElement('label');
      choice.className = 'gg-tour-choice';
      const input = document.createElement('input');
      Object.assign(input, { type: 'radio', name: `gg-tour-${this.name}-${asked}`, value });
      choice.append(input, label);
      return choice;
    }));
    set.append(legend, row);
    if (ends) {
      const words = document.createElement('div');
      words.className = 'gg-tour-ends';
      words.setAttribute('aria-hidden', 'true');
      words.append(...ends.map((text) => Object.assign(document.createElement('span'), { textContent: text })));
      legend.append(Object.assign(document.createElement('span'), {
        className: 'sr-only', textContent: ` From ${choices[0].label}, ${ends[0].toLowerCase()}, to ${choices.at(-1).label}, ${ends[1].toLowerCase()}.`,
      }));
      set.append(words);
    }
    return set;
  }

  _comment(text, later) {
    const label = document.createElement('label');
    label.className = 'gg-tour-comment';
    label.hidden = Boolean(later);
    const area = document.createElement('textarea');
    Object.assign(area, { rows: 2, maxLength: 2000, className: 'textarea textarea-bordered' });
    label.append(`${text} (optional)`, area);
    if (later) this.element.addEventListener('change', () => { label.hidden = false; }, { once: true });
    return label;
  }
}
