window.addArchivePinchZoom = function (surface, onZoom) {
  const pinchThreshold = 1.15;
  const wheelThreshold = 24;
  const wheelPause = 180;
  let touchPinch;
  let safariPinch = false;
  let lastWheelAt = -Infinity;
  let wheelDistance = 0;
  let wheelCommitted = false;

  function scaleDirection(scale) {
    if (scale >= pinchThreshold) return "in";
    if (scale <= 1 / pinchThreshold) return "out";
  }

  surface.addEventListener("wheel", (event) => {
    if (!event.ctrlKey) return;
    event.preventDefault();
    if (touchPinch || safariPinch) return;

    if (event.timeStamp - lastWheelAt > wheelPause) {
      wheelDistance = 0;
      wheelCommitted = false;
    }
    lastWheelAt = event.timeStamp;
    if (wheelCommitted) return;

    const unit = [1, 16, surface.clientHeight][event.deltaMode] ?? 1;
    wheelDistance += event.deltaY * unit;
    if (Math.abs(wheelDistance) < wheelThreshold) return;
    wheelCommitted = true;
    onZoom(wheelDistance < 0 ? "in" : "out", event.clientX, event.clientY);
  }, { passive: false });

  function touchGeometry(touches) {
    const [first, second] = touches;
    return {
      distance: Math.hypot(first.clientX - second.clientX, first.clientY - second.clientY),
      x: (first.clientX + second.clientX) / 2,
      y: (first.clientY + second.clientY) / 2,
    };
  }

  surface.addEventListener("touchstart", (event) => {
    touchPinch = undefined;
    if (event.touches.length !== 2) return;
    const touches = Array.from(event.touches);
    if (!touches.every(({ target }) => surface.contains(target))) return;
    const { distance } = touchGeometry(touches);
    if (distance === 0) return;

    safariPinch = false;
    touchPinch = { startDistance: distance };
    event.preventDefault();
  }, { passive: false });

  surface.addEventListener("touchmove", (event) => {
    if (!touchPinch || event.touches.length !== 2) return;
    event.preventDefault();
    const { distance, x, y } = touchGeometry(event.touches);
    Object.assign(touchPinch, { direction: scaleDirection(distance / touchPinch.startDistance), x, y });
  }, { passive: false });

  surface.addEventListener("touchend", (event) => {
    if (!touchPinch || event.touches.length >= 2) return;
    const { direction, x, y } = touchPinch;
    touchPinch = undefined;
    if (direction) {
      event.preventDefault();
      onZoom(direction, x, y);
    }
  }, { passive: false });

  surface.addEventListener("touchcancel", () => { touchPinch = undefined; });

  // Safari desktop reports trackpad scaling through GestureEvent.
  surface.addEventListener("gesturestart", (event) => {
    event.preventDefault();
    safariPinch = !touchPinch;
  }, { passive: false });

  surface.addEventListener("gesturechange", (event) => { event.preventDefault(); }, { passive: false });

  surface.addEventListener("gestureend", (event) => {
    event.preventDefault();
    if (!safariPinch) return;
    safariPinch = false;
    const direction = scaleDirection(event.scale);
    if (direction) onZoom(direction, event.clientX, event.clientY);
  }, { passive: false });
};
