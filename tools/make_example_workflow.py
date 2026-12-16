"""Writes examples/ref2va_builder.json: ComfyUI's MiniMax H3 Reference to Video graph with the builder node
wired in, the official model files, and bypassed Load Video / Get Video Components / Load Audio nodes ready
for when you have a video or audio reference.

Also writes examples/ref2va_builder.app.json: the same graph saved as an app, which ComfyUI opens in App Mode
with the builder's prompt card, the picture and the noise seed as its inputs and the saved video as its output.

    python tools/make_example_workflow.py

The builder's saved settings below came from the editor's Save button (Full reference, the worked-example
woman defined by <Picture 1>), so the node face shows the same text the node queues. They were saved again by the
redesigned editor (wording 2), which is where the size fields shape / tier / draft / refsize come from, and once more
after Task 18 with the task types worked out from the references (task_auto), which is where the summary's sentences
and the audio files' voice and layer fields come from.

The builder's sockets and outputs are listed in the node's own order (h3_ui.H3PromptBuilderUI): what the redesign
added comes after what was there, so the links of the earlier example keep their slots."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "examples", "ref2va_builder.json")
APP_OUT = os.path.join(ROOT, "examples", "ref2va_builder.app.json")
HF = "https://huggingface.co/Comfy-Org/MiniMax-H3/resolve/main/"
STATE = json.loads(r"""{
 "v": 1,
 "wording": 2,
 "ui": {
  "mode": "ref2va",
  "len": 124,
  "lenMode": "preset",
  "shots": 1
 },
 "vals": {
  "look": "",
  "lookDice": true,
  "s1_style": "cinematic live-action",
  "customLen": "124",
  "shape": "16:9",
  "tier": "native",
  "draft": "0.3",
  "refsize": "match",
  "cw": "1344",
  "ch": "768",
  "emb": "",
  "mount": "",
  "coverage": "",
  "tempo": "custom",
  "pic1_role": "subject definition",
  "pic2_role": "(unused)",
  "pic3_role": "(unused)",
  "pic4_role": "(unused)",
  "pic5_role": "(unused)",
  "pic6_role": "(unused)",
  "pic7_role": "(unused)",
  "pic8_role": "(unused)",
  "pic9_role": "(unused)",
  "video1_role": "(unused)",
  "video1_soundtrack": "(none)",
  "video2_role": "(unused)",
  "video2_soundtrack": "(none)",
  "video3_role": "(unused)",
  "video3_soundtrack": "(none)",
  "audio1_role": "(unused)",
  "audio1_voice_of": "",
  "audio1_layer": "(not stated)",
  "audio2_role": "(unused)",
  "audio2_voice_of": "",
  "audio2_layer": "(not stated)",
  "audio3_role": "(unused)",
  "audio3_voice_of": "",
  "audio3_layer": "(not stated)",
  "task_auto": true,
  "task_1": "reference generation",
  "task_2": "(none)",
  "relation": "",
  "formation": "",
  "subj1_identity": "human · woman",
  "subj1_appearance": "",
  "subj1_attire": "human · in a long red wool coat",
  "subj1_state": "",
  "subj1_prop": "human · holding a paper lantern",
  "subj1_position": "(none)",
  "subj1_source": "Picture 1",
  "subj1_retention": "fully_preserved",
  "subj1_age": "",
  "subj1_build": "",
  "subj1_hair": "",
  "subj1_marks": "",
  "subj1_palette": "",
  "subj1_mood": "",
  "subj1_voice": "(none)",
  "subj1_accent": "",
  "subj2_identity": "",
  "subj2_appearance": "",
  "subj2_attire": "",
  "subj2_state": "",
  "subj2_prop": "",
  "subj2_position": "(none)",
  "subj2_source": "(none)",
  "subj2_retention": "fully_preserved",
  "subj2_age": "",
  "subj2_build": "",
  "subj2_hair": "",
  "subj2_marks": "",
  "subj2_palette": "",
  "subj2_mood": "",
  "subj2_voice": "(none)",
  "subj2_accent": "",
  "subj3_identity": "",
  "subj3_appearance": "",
  "subj3_attire": "",
  "subj3_state": "",
  "subj3_prop": "",
  "subj3_position": "(none)",
  "subj3_source": "(none)",
  "subj3_retention": "fully_preserved",
  "subj3_age": "",
  "subj3_build": "",
  "subj3_hair": "",
  "subj3_marks": "",
  "subj3_palette": "",
  "subj3_mood": "",
  "subj3_voice": "(none)",
  "subj3_accent": "",
  "extras_pic": false,
  "extras_who": "",
  "extras_doing": "go about their business",
  "matchType": true,
  "s1_composition": "wide establishing shot",
  "s1_motion": "(none)",
  "s1_amp": "(default)",
  "s1_speed": "(default)",
  "s1_anchor": "(none)",
  "s1_setting": "in a misty forest",
  "s1_time_of_day": "at dusk",
  "s1_weather": "",
  "s1_atmosphere": "",
  "s1_lighting": "",
  "s1_subj1_here": true,
  "s1_subj1_action": "locomotion · walks slowly forward",
  "s1_subj1_target": "(auto)",
  "s1_subj2_here": true,
  "s1_subj2_action": "",
  "s1_subj2_target": "(auto)",
  "s1_subj3_here": true,
  "s1_subj3_action": "",
  "s1_subj3_target": "(auto)",
  "s1_ost_on": "a sign",
  "s1_ost": "",
  "s1_l1_who": "",
  "s1_l1_verb": "says",
  "s1_l1_lang": "English",
  "s1_l1_off": false,
  "s1_l1_text": "",
  "s1_l2_who": "",
  "s1_l2_verb": "says",
  "s1_l2_lang": "English",
  "s1_l2_off": false,
  "s1_l2_text": "",
  "s1_l3_who": "",
  "s1_l3_verb": "says",
  "s1_l3_lang": "English",
  "s1_l3_off": false,
  "s1_l3_text": "",
  "s1_l4_who": "",
  "s1_l4_verb": "says",
  "s1_l4_lang": "English",
  "s1_l4_off": false,
  "s1_l4_text": "",
  "s1_extra": "",
  "s2_cutp": "0.5806",
  "s2_composition": "wide establishing shot",
  "s2_motion": "(none)",
  "s2_amp": "(default)",
  "s2_speed": "(default)",
  "s2_anchor": "(none)",
  "s2_setting": "in a misty forest",
  "s2_time_of_day": "",
  "s2_weather": "",
  "s2_atmosphere": "",
  "s2_lighting": "",
  "s2_subj1_here": true,
  "s2_subj1_action": "",
  "s2_subj1_target": "(auto)",
  "s2_subj2_here": true,
  "s2_subj2_action": "",
  "s2_subj2_target": "(auto)",
  "s2_subj3_here": true,
  "s2_subj3_action": "",
  "s2_subj3_target": "(auto)",
  "s2_ost_on": "a sign",
  "s2_ost": "",
  "s2_l1_who": "",
  "s2_l1_verb": "says",
  "s2_l1_lang": "English",
  "s2_l1_off": false,
  "s2_l1_text": "",
  "s2_l2_who": "",
  "s2_l2_verb": "says",
  "s2_l2_lang": "English",
  "s2_l2_off": false,
  "s2_l2_text": "",
  "s2_l3_who": "",
  "s2_l3_verb": "says",
  "s2_l3_lang": "English",
  "s2_l3_off": false,
  "s2_l3_text": "",
  "s2_l4_who": "",
  "s2_l4_verb": "says",
  "s2_l4_lang": "English",
  "s2_l4_off": false,
  "s2_l4_text": "",
  "s2_extra": "",
  "s3_cutp": "0.9999",
  "s3_composition": "wide establishing shot",
  "s3_motion": "(none)",
  "s3_amp": "(default)",
  "s3_speed": "(default)",
  "s3_anchor": "(none)",
  "s3_setting": "in a misty forest",
  "s3_time_of_day": "",
  "s3_weather": "",
  "s3_atmosphere": "",
  "s3_lighting": "",
  "s3_subj1_here": true,
  "s3_subj1_action": "",
  "s3_subj1_target": "(auto)",
  "s3_subj2_here": true,
  "s3_subj2_action": "",
  "s3_subj2_target": "(auto)",
  "s3_subj3_here": true,
  "s3_subj3_action": "",
  "s3_subj3_target": "(auto)",
  "s3_ost_on": "a sign",
  "s3_ost": "",
  "s3_l1_who": "",
  "s3_l1_verb": "says",
  "s3_l1_lang": "English",
  "s3_l1_off": false,
  "s3_l1_text": "",
  "s3_l2_who": "",
  "s3_l2_verb": "says",
  "s3_l2_lang": "English",
  "s3_l2_off": false,
  "s3_l2_text": "",
  "s3_l3_who": "",
  "s3_l3_verb": "says",
  "s3_l3_lang": "English",
  "s3_l3_off": false,
  "s3_l3_text": "",
  "s3_l4_who": "",
  "s3_l4_verb": "says",
  "s3_l4_lang": "English",
  "s3_l4_off": false,
  "s3_l4_text": "",
  "s3_extra": "",
  "s4_cutp": "",
  "s4_composition": "wide establishing shot",
  "s4_motion": "(none)",
  "s4_amp": "(default)",
  "s4_speed": "(default)",
  "s4_anchor": "(none)",
  "s4_setting": "in a misty forest",
  "s4_time_of_day": "",
  "s4_weather": "",
  "s4_atmosphere": "",
  "s4_lighting": "",
  "s4_subj1_here": true,
  "s4_subj1_action": "",
  "s4_subj1_target": "(auto)",
  "s4_subj2_here": true,
  "s4_subj2_action": "",
  "s4_subj2_target": "(auto)",
  "s4_subj3_here": true,
  "s4_subj3_action": "",
  "s4_subj3_target": "(auto)",
  "s4_ost_on": "a sign",
  "s4_ost": "",
  "s4_l1_who": "",
  "s4_l1_verb": "says",
  "s4_l1_lang": "English",
  "s4_l1_off": false,
  "s4_l1_text": "",
  "s4_l2_who": "",
  "s4_l2_verb": "says",
  "s4_l2_lang": "English",
  "s4_l2_off": false,
  "s4_l2_text": "",
  "s4_l3_who": "",
  "s4_l3_verb": "says",
  "s4_l3_lang": "English",
  "s4_l3_off": false,
  "s4_l3_text": "",
  "s4_l4_who": "",
  "s4_l4_verb": "says",
  "s4_l4_lang": "English",
  "s4_l4_off": false,
  "s4_l4_text": "",
  "s4_extra": "",
  "s5_cutp": "",
  "s5_composition": "wide establishing shot",
  "s5_motion": "(none)",
  "s5_amp": "(default)",
  "s5_speed": "(default)",
  "s5_anchor": "(none)",
  "s5_setting": "in a misty forest",
  "s5_time_of_day": "",
  "s5_weather": "",
  "s5_atmosphere": "",
  "s5_lighting": "",
  "s5_subj1_here": true,
  "s5_subj1_action": "",
  "s5_subj1_target": "(auto)",
  "s5_subj2_here": true,
  "s5_subj2_action": "",
  "s5_subj2_target": "(auto)",
  "s5_subj3_here": true,
  "s5_subj3_action": "",
  "s5_subj3_target": "(auto)",
  "s5_ost_on": "a sign",
  "s5_ost": "",
  "s5_l1_who": "",
  "s5_l1_verb": "says",
  "s5_l1_lang": "English",
  "s5_l1_off": false,
  "s5_l1_text": "",
  "s5_l2_who": "",
  "s5_l2_verb": "says",
  "s5_l2_lang": "English",
  "s5_l2_off": false,
  "s5_l2_text": "",
  "s5_l3_who": "",
  "s5_l3_verb": "says",
  "s5_l3_lang": "English",
  "s5_l3_off": false,
  "s5_l3_text": "",
  "s5_l4_who": "",
  "s5_l4_verb": "says",
  "s5_l4_lang": "English",
  "s5_l4_off": false,
  "s5_l4_text": "",
  "s5_extra": "",
  "snd_ambient": "steady rain",
  "snd_action_sfx": "",
  "snd_human_nonverbal": "",
  "exsnd": "",
  "silent": false,
  "mus_instrumentation": "solo piano",
  "mus_tempo": "",
  "mus_rhythm": "",
  "mus_dynamics": "",
  "nomus": false
 },
 "vary": [],
 "own": [],
 "held": [
  "s1_composition",
  "s1_setting",
  "s1_style",
  "s2_composition",
  "s2_setting",
  "s3_composition",
  "s3_setting"
 ],
 "summary": "ref2va · 5.17s · 1 shot(s) · 1 subject(s)",
 "preview": "subject_definitions:\n<Subject 1> is the woman in <Picture 1>, in a long red wool coat.\n\nsummary:\n[reference generation] The target video shows <Subject 1> in a misty forest, at dusk. It runs 5.2 seconds as a single shot.\n\nretention_analysis",
 "warnings": 0
}""")
BUILDER_OUT = [("prompt", "STRING"), ("length_frames", "INT"), ("duration_s", "FLOAT"), ("random_picks", "STRING"),
               ("width", "INT"), ("height", "INT"), ("warnings", "STRING"), ("ref_image_size", "COMBO")]
BUILDER_IN = [("length", "INT", None, True), ("seconds", "FLOAT", None, True), ("width", "INT", None, True),
              ("height", "INT", None, True)]
NOTE = ("Video and audio references: Load Video, Get Video Components and Load Audio start bypassed (purple). "
        "When you have a file, pick it, select the nodes and press Ctrl+B to turn them on, then raise Videos or "
        "Audio files on the builder's References tab. Reference videos should be 24 fps and 2-15 seconds.\n\n"
        "The reference node numbers what is connected, in socket order: fill ref_image_0, ref_image_1, ... with "
        "no gaps. A bypassed loader leaves its socket empty, so the references after it move up a number.")


class Graph:
    def __init__(self):
        self.nodes, self.links = [], []

    def node(self, type_, pos, size, inputs=(), outputs=(), widgets=None, mode=0, title=None, props=None):
        """inputs: (name, type, widget_name or None, optional); outputs: (name, type)."""
        ins = []
        for name, typ, widget, optional in inputs:
            i = {"name": name, "type": typ, "link": None}
            if "." in name:
                i["label"] = name.split(".", 1)[1]
            if optional:
                i["shape"] = 7
            if widget:
                i["widget"] = {"name": widget}
            ins.append(i)
        props = props if props is not None else {"cnr_id": "comfy-core", "ver": "0.47.0"}
        n = {"id": len(self.nodes) + 1, "type": type_, "pos": list(pos), "size": list(size), "flags": {},
             "order": len(self.nodes), "mode": mode, "inputs": ins,
             "outputs": [{"name": nm, "type": typ, "links": []} for nm, typ in outputs],
             "properties": {**props, "Node name for S&R": type_}, "widgets_values": widgets or []}
        if title:
            n["title"] = title
        self.nodes.append(n)
        return n

    def link(self, src, out, dst, inp):
        o = next(k for k, x in enumerate(src["outputs"]) if x["name"] == out)
        t = next(k for k, x in enumerate(dst["inputs"]) if x["name"] == inp)
        lid = len(self.links) + 1
        self.links.append([lid, src["id"], o, dst["id"], t, src["outputs"][o]["type"]])
        src["outputs"][o]["links"].append(lid)
        dst["inputs"][t]["link"] = lid

    def workflow(self):
        return {"id": "8f3c6f1e-7a52-4c1b-9d3e-a3b000000001", "revision": 0,
                "last_node_id": len(self.nodes), "last_link_id": len(self.links), "nodes": self.nodes,
                "links": self.links, "groups": [], "config": {}, "extra": {"ds": {"scale": 0.6, "offset": [40, 60]}},
                "version": 0.4}


def model(kind, name):
    return {"cnr_id": "comfy-core", "ver": "0.47.0", "models": [{"name": name, "url": HF + kind + "/" + name, "directory": kind}]}


def build():
    g = Graph()
    unet = g.node("UNETLoader", (0, 0), (560, 90), outputs=[("MODEL", "MODEL")],
                  widgets=["minimax_h3_ref2va_pruned_int8_convrot.safetensors", "default"],
                  props=model("diffusion_models", "minimax_h3_ref2va_pruned_int8_convrot.safetensors"))
    clip = g.node("CLIPLoader", (0, 130), (560, 110), outputs=[("CLIP", "CLIP")],
                  widgets=["qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "minimax", "default"],
                  props=model("text_encoders", "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors"))
    vvae = g.node("VAELoader", (0, 280), (560, 60), outputs=[("VAE", "VAE")], widgets=["minimax_h3_video_vae_fp16.safetensors"],
                  props=model("vae", "minimax_h3_video_vae_fp16.safetensors"))
    avae = g.node("VAELoader", (0, 380), (560, 60), outputs=[("VAE", "VAE")], widgets=["minimax_h3_audio_vae_fp32.safetensors"],
                  props=model("vae", "minimax_h3_audio_vae_fp32.safetensors"))
    builder = g.node("H3PromptBuilderUI", (600, 0), (460, 420), inputs=BUILDER_IN, outputs=BUILDER_OUT,
                     widgets=[json.dumps(STATE, ensure_ascii=False), 0, "fixed", "random (seed picks, uses weights)", "warn"],
                     title="MiniMax H3 Prompt Builder", props={"aux_id": "smas296-art/vigilant-waffle"})
    image = g.node("LoadImage", (600, 460), (300, 330), outputs=[("IMAGE", "IMAGE"), ("MASK", "MASK")],
                   widgets=["your_subject.png", "image"], title="Load Image (Picture 1)")
    video = g.node("LoadVideo", (600, 830), (300, 330), outputs=[("VIDEO", "VIDEO")], widgets=["your_video.mp4", "image"], mode=4)
    parts = g.node("GetVideoComponents", (940, 830), (240, 130), inputs=[("video", "VIDEO", None, False)],
                   outputs=[("images", "IMAGE"), ("audio", "AUDIO"), ("fps", "FLOAT"), ("bit_depth", "COMBO"),
                            ("color_space", "COMBO")], mode=4)
    audio = g.node("LoadAudio", (940, 1000), (300, 140), outputs=[("AUDIO", "AUDIO")], widgets=["your_audio.wav", ""], mode=4)
    g.node("Note", (1220, 830), (420, 260), widgets=[NOTE], title="Video and audio references", props={})
    ref = g.node("MiniMaxH3ReferenceToVideo", (1220, 0), (320, 330),
                 inputs=[("clip", "CLIP", None, False), ("vae", "VAE", None, True), ("audio_vae", "VAE", None, True),
                         ("ref_images.ref_image_0", "IMAGE", None, True), ("ref_images.ref_image_1", "IMAGE", None, True),
                         ("ref_videos.ref_video_0", "IMAGE", None, True),
                         ("ref_video_audios.ref_video_audio_0", "AUDIO", None, True),
                         ("ref_audios.ref_audio_0", "AUDIO", None, True),
                         ("prompt", "STRING", "prompt", False), ("width", "INT", "width", False),
                         ("height", "INT", "height", False), ("length", "INT", "length", False),
                         ("ref_image_size", "COMBO", "ref_image_size", False)],
                 outputs=[("positive", "CONDITIONING"), ("LATENT", "LATENT")], widgets=["", 1344, 768, 124, "match"])
    noise = g.node("RandomNoise", (1580, 0), (300, 90), outputs=[("NOISE", "NOISE")], widgets=[0, "randomize"])
    guider = g.node("BasicGuider", (1580, 130), (300, 50), inputs=[("model", "MODEL", None, False),
                                                                   ("conditioning", "CONDITIONING", None, False)],
                    outputs=[("GUIDER", "GUIDER")])
    sampler = g.node("KSamplerSelect", (1580, 220), (300, 60), outputs=[("SAMPLER", "SAMPLER")], widgets=["res_multistep"])
    sched = g.node("BasicScheduler", (1580, 320), (300, 110), inputs=[("model", "MODEL", None, False)],
                   outputs=[("SIGMAS", "SIGMAS")], widgets=["simple", 20, 1])
    sca = g.node("SamplerCustomAdvanced", (1920, 0), (280, 130),
                 inputs=[("noise", "NOISE", None, False), ("guider", "GUIDER", None, False), ("sampler", "SAMPLER", None, False),
                         ("sigmas", "SIGMAS", None, False), ("latent_image", "LATENT", None, False)],
                 outputs=[("output", "LATENT"), ("denoised_output", "LATENT")])
    dec = g.node("VAEDecode", (2240, 0), (220, 50), inputs=[("samples", "LATENT", None, False), ("vae", "VAE", None, False)],
                 outputs=[("IMAGE", "IMAGE")])
    deca = g.node("VAEDecodeAudio", (2240, 90), (220, 50), inputs=[("samples", "LATENT", None, False), ("vae", "VAE", None, False)],
                  outputs=[("AUDIO", "AUDIO")])
    make = g.node("CreateVideo", (2240, 180), (270, 150), inputs=[("images", "IMAGE", None, False), ("audio", "AUDIO", None, True)],
                  outputs=[("VIDEO", "VIDEO")], widgets=[24, 8, "sRGB", "none"])
    save = g.node("SaveVideo", (2240, 370), (420, 330), inputs=[("video", "VIDEO", None, False)],
                  widgets=["video/MiniMax_H3", "auto", "auto", "auto"])

    for a, o, b, i in [(builder, "prompt", ref, "prompt"), (builder, "length_frames", ref, "length"),
                       (builder, "width", ref, "width"), (builder, "height", ref, "height"),
                       (clip, "CLIP", ref, "clip"), (vvae, "VAE", ref, "vae"), (avae, "VAE", ref, "audio_vae"),
                       (image, "IMAGE", ref, "ref_images.ref_image_0"), (video, "VIDEO", parts, "video"),
                       (parts, "images", ref, "ref_videos.ref_video_0"),
                       (parts, "audio", ref, "ref_video_audios.ref_video_audio_0"),
                       (audio, "AUDIO", ref, "ref_audios.ref_audio_0"),
                       (unet, "MODEL", guider, "model"), (unet, "MODEL", sched, "model"),
                       (ref, "positive", guider, "conditioning"), (noise, "NOISE", sca, "noise"),
                       (guider, "GUIDER", sca, "guider"), (sampler, "SAMPLER", sca, "sampler"),
                       (sched, "SIGMAS", sca, "sigmas"), (ref, "LATENT", sca, "latent_image"),
                       (sca, "output", dec, "samples"), (vvae, "VAE", dec, "vae"),
                       (sca, "output", deca, "samples"), (avae, "VAE", deca, "vae"),
                       (dec, "IMAGE", make, "images"), (deca, "AUDIO", make, "audio"), (make, "VIDEO", save, "video"),
                       (builder, "ref_image_size", ref, "ref_image_size")]:
        g.link(a, o, b, i)
    return g.workflow()


def build_app():
    """The example as ComfyUI saves it from "Build an app" (frontend 1.59.15, src/stores/appModeStore.ts and
    workflowSchema.ts): extra.linearMode opens it in App Mode, extra.linearData lists its inputs and outputs. An input is
    [node id, widget name], the form every frontend with App Mode reads; 1.59 rewrites it to its own widget ids when
    it next saves the file. The builder's input is its prompt card, the widget js/h3_builder.js adds as "h3pb_summary".
    Nothing of a bypassed node is listed: it would do nothing in the app.

    App Mode lists an input by its label. The card names itself "Prompt". The picture and the seed are named here the way
    ComfyUI saves an input renamed in the app: as the label of the widget's own socket on the node (utils/widgetUtil.ts:
    renameWidget; LGraphNode.configure gives it back to the widget). Neither node has another input, so no link moves."""
    wf = build()
    node = {n["type"]: n["id"] for n in wf["nodes"] if n["mode"] == 0}
    for type_, widget, typ, label in (("LoadImage", "image", "COMBO", "Picture 1"), ("RandomNoise", "noise_seed", "INT", "Seed")):
        n = next(x for x in wf["nodes"] if x["type"] == type_)
        assert not n["inputs"], type_
        n["inputs"] = [{"name": widget, "type": typ, "widget": {"name": widget}, "link": None, "label": label}]
    wf["id"] = "8f3c6f1e-7a52-4c1b-9d3e-a3b000000002"
    wf["extra"] = {**wf["extra"], "linearMode": True, "linearData": {
        "inputs": [[node["H3PromptBuilderUI"], "h3pb_summary"], [node["LoadImage"], "image"], [node["RandomNoise"], "noise_seed"]],
        "outputs": [node["SaveVideo"]]}}
    return wf


if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    for path, wf in ((OUT, build()), (APP_OUT, build_app())):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(wf, f, indent=1, ensure_ascii=False)
            f.write("\n")
        print("wrote", os.path.relpath(path, ROOT))
