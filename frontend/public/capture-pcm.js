class CapturePcm extends AudioWorkletProcessor {
  process(inputs) {
    const mono = inputs[0]?.[0];
    if (mono?.length) this.port.postMessage(mono);
    return true;
  }
}
registerProcessor('capture-pcm', CapturePcm);
