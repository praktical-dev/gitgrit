const MARGIN = 6;

// The light around the element a step is about; the rest of the page dims but stays usable.
export class TourLight {
  constructor(root) {
    this.element = document.createElement('div');
    this.element.className = 'gg-tour-light';
    this.element.hidden = true;
    root.append(this.element);
  }

  on(box) {
    const { style } = this.element;
    style.top = `${box.top - MARGIN}px`;
    style.left = `${box.left - MARGIN}px`;
    style.width = `${box.width + 2 * MARGIN}px`;
    style.height = `${box.height + 2 * MARGIN}px`;
    this.element.hidden = false;
  }

  off() {
    this.element.hidden = true;
  }
}
