"""Bounded offline educational sound and geometric model generation.

No downloaded models, external requests, device control, or executable outputs.
"""
from array import array
from io import BytesIO
import math
import sys
import wave

from app.services.artifacts.artifact_manager_service import ArtifactManagerService


class LocalMediaService:
    SAMPLE_RATE = 22050
    # Original, small synthetic note patterns, not arrangements of existing songs.
    MELODIES = {
        "bright": (60, 64, 69, 67, 62, 65, 64, 60),
        "gentle": (57, 60, 64, 62, 65, 64, 60, 57),
        "curious": (62, 65, 67, 64, 69, 67, 65, 62),
    }
    SOUNDS = {"soft_chime": (523.25, 659.25, 783.99),
              "gentle_bell": (440.0, 880.0),
              "page_turn": (330.0, 495.0, 660.0)}

    def __init__(self, artifacts=None):
        self.artifacts = artifacts or ArtifactManagerService()

    @classmethod
    def _render(cls, segments):
        samples = array("h")
        for frequencies, seconds in segments:
            frames = int(cls.SAMPLE_RATE * seconds)
            for i in range(frames):
                t = i / cls.SAMPLE_RATE
                envelope = min(1.0, i / 220, (frames - i - 1) / 440)
                sample = sum(math.sin(2 * math.pi * f * t) for f in frequencies) / len(frequencies)
                samples.append(round(3500 * envelope * sample))
        if sys.byteorder != "little":
            samples.byteswap()
        output = BytesIO()
        with wave.open(output, "wb") as writer:
            writer.setnchannels(1)
            writer.setsampwidth(2)
            writer.setframerate(cls.SAMPLE_RATE)
            writer.writeframes(samples.tobytes())
        return output.getvalue(), len(samples)

    def sound(self, style, duration_seconds):
        if style not in self.SOUNDS or type(duration_seconds) is not int or not 1 <= duration_seconds <= 3:
            raise ValueError("Choose a supported sound and a duration of 1 to 3 seconds")
        content, frames = self._render([(self.SOUNDS[style], duration_seconds)])
        artifact = self.artifacts.create_binary_artifact("audio", content, "local_sound_effect", "wav")
        return {"success": True, "kind": "sound_effect", "format": "wav", "frames": frames,
                "sample_rate": self.SAMPLE_RATE, "artifact": artifact}

    def music(self, style, tempo, repeats):
        if style not in self.MELODIES or type(tempo) is not int or not 60 <= tempo <= 140 or type(repeats) is not int or not 1 <= repeats <= 3:
            raise ValueError("Choose a melody, tempo 60-140, and 1-3 repeats")
        notes = self.MELODIES[style] * repeats
        segments = [((440 * 2 ** ((note - 69) / 12),), 60 / tempo) for note in notes]
        content, frames = self._render(segments)
        artifact = self.artifacts.create_binary_artifact("audio", content, "local_original_melody", "wav")
        return {"success": True, "kind": "original_melody", "format": "wav", "notes": list(notes),
                "tempo": tempo, "frames": frames, "sample_rate": self.SAMPLE_RATE, "artifact": artifact}

    def model(self, shape, size):
        if shape not in {"cube", "pyramid", "triangular_prism"} or type(size) is not int or not 1 <= size <= 10:
            raise ValueError("Choose an educational solid and size 1-10")
        if shape == "cube":
            vertices = [(0,0,0),(1,0,0),(1,1,0),(0,1,0),(0,0,1),(1,0,1),(1,1,1),(0,1,1)]
            faces = [(4,3,2,1),(5,6,7,8),(1,2,6,5),(2,3,7,6),(3,4,8,7),(4,1,5,8)]
        elif shape == "pyramid":
            vertices = [(0,0,0),(1,0,0),(1,1,0),(0,1,0),(.5,.5,1)]
            faces = [(4,3,2,1),(1,2,5),(2,3,5),(3,4,5),(4,1,5)]
        else:
            vertices = [(0,0,0),(1,0,0),(.5,1,0),(0,0,1),(1,0,1),(.5,1,1)]
            faces = [(3,2,1),(4,5,6),(1,2,5,4),(2,3,6,5),(3,1,4,6)]
        scaled = [[coordinate * size for coordinate in vertex] for vertex in vertices]
        obj = "# Lumira educational geometric model\n" + "\n".join(
            "v " + " ".join(format(n, ".6g") for n in vertex) for vertex in scaled
        ) + "\n" + "\n".join("f " + " ".join(map(str, face)) for face in faces) + "\n"
        artifact = self.artifacts.create_artifact("exports", obj, "local_geometry_model", "obj")
        return {"success": True, "kind": "educational_mesh", "format": "obj", "shape": shape,
                "vertices": scaled, "faces": [list(face) for face in faces], "artifact": artifact}
