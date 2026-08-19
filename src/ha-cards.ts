import { CARD_VERSION } from './const';

const globalScope = window as unknown as { __HAC_BUNDLE_VERSION__?: string };

if (globalScope.__HAC_BUNDLE_VERSION__) {
  // The bundle is loaded twice (usually a leftover Lovelace resource entry next
  // to the URL the integration injects). Both copies race to register the same
  // custom element tags, which renders cards from whichever copy won.
  console.warn(
    `[HA-CARDS] Bundle already loaded (v${globalScope.__HAC_BUNDLE_VERSION__}), this copy is v${CARD_VERSION}. ` +
      'Remove the ha-mushroom-cards.js entry from Settings → Dashboards → Resources.',
  );
} else {
  console.info(
    `%c HA-CARDS %c v${CARD_VERSION} `,
    'color: white; background: #555; font-weight: bold; padding: 2px 6px; border-radius: 4px 0 0 4px;',
    'color: white; background: #1976d2; font-weight: bold; padding: 2px 6px; border-radius: 0 4px 4px 0;',
  );
}

globalScope.__HAC_BUNDLE_VERSION__ = globalScope.__HAC_BUNDLE_VERSION__ ?? CARD_VERSION;

import './cards/air-purifier-card/air-purifier-card';
import './cards/light-card/light-card';
import './cards/plug-card/plug-card';
import './cards/plug-group-card/plug-group-card';
import './cards/timer-card/timer-card';

// Safety net: rebuild any error cards that HA's built-in whenDefined hook did
// not catch. HA hides hui-error-card for 2s and rebuilds it once the tag gets
// defined, but the listener is registered with { once: true } and can be missed
// when the bundle executes while the view is still being built.
setTimeout(() => {
  const walk = (node: Document | ShadowRoot | Element): void => {
    if (node instanceof Element) {
      if (node.localName === 'hui-error-card') {
        node.dispatchEvent(new Event('ll-rebuild', { bubbles: true, composed: true }));
        return;
      }
      if (node.shadowRoot) walk(node.shadowRoot);
    }
    const children = (node as ParentNode).children;
    if (children) {
      for (let i = 0; i < children.length; i++) {
        walk(children[i]);
      }
    }
  };
  walk(document);
}, 500);
