import { GuidedTour } from './guided_tour.js';

const root = document.getElementById('guided-tour');
if (root) new GuidedTour(root, JSON.parse(document.getElementById('guided-tour-data').textContent)).start();
