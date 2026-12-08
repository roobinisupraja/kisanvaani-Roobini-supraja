class CapturePcm extends AudioWorkletProcessor {
  constructor({ processorOptions }) {
    super();
    this.remaining = processorOptions.maxSamples;
    this.buffer = new ArrayBuffer(8192);
    this.view = new DataView(this.buffer);
    this.offset = 0;
    this.phase = 0;
    this.sum = 0;
    this.finished = false;
    this.port.onmessage = ({ data }) => {
      if (data === 'finish') this.finish(false);
    };
  }

  flush() {
    if (!this.offset) return;
    const pcm = this.offset === this.buffer.byteLength ? this.buffer : this.buffer.slice(0, this.offset);
    this.port.postMessage({ pcm }, [pcm]);
    this.buffer = new ArrayBuffer(8192);
    this.view = new DataView(this.buffer);
    this.offset = 0;
  }

  finish(atCapacity) {
    if (this.finished) return;
    this.finished = true;
    this.flush();
    this.port.postMessage({ done: true, atCapacity });
  }

  process(inputs) {
    if (this.finished) return false;
    const mono = inputs[0]?.[0];
    if (!mono) return true;
    for (const sample of mono) {
      // Integrate each input sample over the portion it covers of a 16 kHz frame.
      let weight = 16000;
      while (weight > 0) {
        const used = Math.min(weight, sampleRate - this.phase);
        this.sum += sample * used;
        this.phase += used;
        weight -= used;
        if (this.phase !== sampleRate) continue;
        const value = Math.min(1, Math.max(-1, this.sum / sampleRate));
        this.view.setInt16(this.offset, value * (value < 0 ? 32768 : 32767), true);
        this.offset += 2;
        this.phase = 0;
        this.sum = 0;
        if (this.offset === this.buffer.byteLength) this.flush();
        if (--this.remaining === 0) {
          this.finish(true);
          return false;
        }
      }
    }
    return true;
  }
}
registerProcessor('capture-pcm', CapturePcm);
