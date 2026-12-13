/** A hidden target canvas has zero client dimensions while another room owns
 * the screen. Prepare it using the existing renderer's logical viewport;
 * never unhide the previous scene or use device-pixel backing dimensions. */
export function sceneViewport(canvas, renderer) {
  const valid = value => Number.isFinite(value) && value > 0;
  let width = canvas?.clientWidth, height = canvas?.clientHeight;
  if (!valid(width) || !valid(height)) {
    const size = renderer?.getSize?.({set(x, y) {this.x=x;this.y=y;return this;}});
    if (!valid(width)) width=size?.x;
    if (!valid(height)) height=size?.y;
  }
  const view=canvas?.ownerDocument?.defaultView;
  if (!valid(width)) width=view?.innerWidth;
  if (!valid(height)) height=view?.innerHeight;
  if (!valid(width) || !valid(height)) throw TypeError('Positive logical scene viewport unavailable');
  return {width,height};
}
