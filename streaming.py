"""Choose quiet boundaries for background decoding, preserving every audio frame."""
import math


class Meter:
    def __init__(self):
        self.floor = 22.
        self.level = 0.
        self.energy = 0.

    def update(self, chunk):
        samples = memoryview(chunk).cast("h")
        rms = math.sqrt(sum(x*x for x in samples)/max(len(samples),1))
        self.energy = rms
        # Follow falling noise quickly, rising noise slowly. This gate is only
        # for display and locating pauses. It never filters microphone audio.
        self.floor += (.08 if rms < self.floor else .004)*(min(rms,220)-self.floor)
        threshold = max(16., self.floor*2.6)
        self.level = min(1., math.sqrt(max(0.,rms-threshold)/1350))
        return self.level


class Rolling:
    def __init__(self, pool, engine, channels=2):
        self.pool = pool
        self.engine = engine
        self.frame = 640*channels
        self.channels = channels
        self.parts = []
        self.offset = 0
        self.energy = []
        self.quiet = 0

    def add(self, data, meter):
        self.energy.append(meter.energy)
        self.quiet = self.quiet+1 if not meter.level else 0
        n = len(self.energy)
        if n >= 265 and self.quiet >= 15:
            cut = n-6
        elif n >= 600:
            # No long pause. Keep the trailing half-second for the next batch.
            cut = min(range(375,575), key=lambda i: sum(self.energy[i-2:i+2]))
        else:
            return
        end = self.offset + cut*self.frame
        self.parts.append(self.pool.submit(self.decode, bytes(data[self.offset:end])))
        self.offset = end
        del self.energy[:cut]
        self.quiet = 0

    def decode(self, data):
        text = self.engine.decode(data,self.channels)
        return text, self.engine.raw, self.engine.silent

    def cancel(self):
        for part in self.parts:
            part.cancel()

    def finish(self, data):
        if self.offset < len(data):
            self.parts.append(self.pool.submit(self.decode, bytes(data[self.offset:])))
        return self.parts


def combine(parts):
    results = [part.result() for part in parts]
    text = " ".join(t for t,_,_ in results if t)
    raw = " ".join(r for _,r,_ in results if r)
    return text,raw,all(silent for _,_,silent in results)
