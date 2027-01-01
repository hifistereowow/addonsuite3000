"""The two class videos: Paladin Seals, and the warlock addons (Warlock Drain, Warlock Stones, Wand Right-Click).
Every scene is the real addon running in the widget simulation (made-up names, items and numbers), drawn with the game's own icons from the gallery's
icon folder (gallery_icons.py, WOW_ICONS; fetch_game_icons.py fills it) and with painted stand-ins for any icon that folder does not have.

    python3 -I tools/video_class.py voice paladin|warlock          the narration only (the voice is slow: do this first)
    python3 -I tools/video_class.py preview paladin|warlock T ...   PNGs of the picture at the given seconds, in /tmp/video_class/<name>/preview
    python3 -I tools/video_class.py build paladin|warlock           the whole video: /tmp/video_class/<name>/<title>.mp4
"""
import os, sys, json, math, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
import cv2

WORK = os.environ.get('VIDEO_CLASS_WORK', '/tmp/video_class')

# ------------------------------------------------------------------------------------------------------------------ what the voice says
# {item: [(sentence, speed), ...]}; "three thousand", "Curse Forge" are spelled the way the voice says them
PALADIN_VOICE = {
    'title': [("Addon Suite three thousand.", 0.95), ("Paladin Seals: your seal, your shield and your swing, always in sight.", 1.0)],
    'hub0': [("Paladin Seals lives in the suite window, with its own page and an on-off switch.", 1.0)],
    'hub1': [("Choose Retribution or Protection, or let it follow what you've learned.", 1.0)],
    'seal0': [("The big gauge shows your seal: its icon, and a ring that runs down with the time you have left.", 1.0)],
    'seal1': [("The seconds sit on top.", 1.0), ("When time is short, the ring glows red, so you can refresh the seal in time.", 1.0)],
    'seal2': [("Cast it again and the ring starts over.", 1.0), ("Switch to another seal, and the icon follows.", 1.0)],
    'seal3': [("And in a fight, if the game says your seal is gone, the gauge tells you: no seal.", 1.0)],
    'gauge0': [("Beside it sits a second gauge.", 1.0), ("Protection gets Holy Shield, with its charges.", 1.0)],
    'gauge1': [("Retribution gets Vengeance, with its stacks.", 1.0)],
    'ham0': [("When your target is down to twenty percent health, a Hammer of Wrath icon lights up above the seal.", 1.0)],
    'swing0': [("The swing timer is a bar under the ring that fills until your next melee swing.", 1.0)],
    'swing1': [("It turns orange for the last moments, and fades away soon after you stop fighting.", 1.0)],
    'rem0': [("Missing a blessing, an aura, or Righteous Fury? A button for it appears.", 1.0), ("Click it to cast it on yourself.", 1.0)],
    'rem1': [("The buttons hide while you fight, and are back when it's over.", 1.0)],
    'opt0': [("Every gauge can be switched off, resized, and moved.", 1.0)],
    'opt1': [("Unlock, drag them where you want them, and lock again.", 1.0)],
    'outro0': [("Seal, shield and swing.", 0.96)],
    'outro1': [("Free on Curse Forge. Search for Addon Suite three thousand.", 1.0)],
}
WARLOCK_VOICE = {
    'title': [("Addon Suite three thousand.", 0.95), ("Warlock tools: one button for your drains, one for your stones, and a wand.", 1.0)],
    'hub0': [("Warlock Drain and Warlock Stones have their own pages in the suite window.", 1.0)],
    'hub1': [("Each has an on-off switch, and they load only on warlocks.", 1.0)],
    'dr0': [("Warlock Drain puts Drain Life, Drain Soul and Health Funnel on one button.", 1.0)],
    'dr1': [("Press the key, and the game decides what kind of unit it is, every single time.", 1.0)],
    'dr2': [("An enemy gets Drain Life.", 1.0)],
    'dr3': [("Below the percentage you set, it becomes Drain Soul, and a soul badge lights up.", 1.0)],
    'dr4': [("Your own demon gets Health Funnel.", 1.0)],
    'dr5': [("The unit under your mouse counts first, then your target.", 1.0)],
    'dr6': [("Shift-click is always Drain Soul.", 1.0), ("Control-click is always Drain Life.", 1.0), ("Right-click funnels your demon.", 1.0)],
    'dr7': [("Prefer your action bars? One click makes the drain macros for you,", 1.0), ("and a macro for every curse you've learned, plus Corruption.", 1.0)],
    'dr8': [("They cast on the unit under your mouse, or on your target, and they work without the addon.", 1.0)],
    'st0': [("Warlock Stones is one button for your Healthstone and your Soulstone.", 1.0)],
    'st1': [("It creates the first stone you're missing that your mana can pay for, and hides itself once you carry both.", 1.0)],
    'st2': [("A card shows what's missing, what the button creates, and what it costs.", 1.0)],
    'st3': [("Every stone takes a Soul Shard, and a small plate counts them.", 1.0), ("With none, the button says no shard, and waits.", 1.0)],
    'wand0': [("And Wand Right-Click works for warlocks, too.", 1.0)],
    'wand1': [("Right-click a hostile monster to target it and start your wand.", 1.0), ("Friendly units, quest givers and corpses keep the normal right-click.", 1.0)],
    'outro0': [("Warlock tools, in one suite.", 0.96)],
    'outro1': [("Free on Curse Forge. Search for Addon Suite three thousand.", 1.0)],
}
VOICES = {'paladin': PALADIN_VOICE, 'warlock': WARLOCK_VOICE}


def key(name, item):
    return '%s_%s' % (name[0], item)


def narration(name):
    return {key(name, k): v for k, v in VOICES[name].items()}


TITLES = {'paladin': 'Addon Suite 3000 Paladin', 'warlock': 'Addon Suite 3000 Warlock'}


def scenes_for(name, S):
    if name == 'paladin':
        import video_paladin as m
    else:
        import video_warlock as m
    return m.build_scenes(S)


def context(name):
    import video_lib as vl
    import video_paladin as vp
    voice = '%s/voice' % WORK
    d = vl.synth(narration(name), voice)
    return vp.Ctx(voice, d)


if __name__ == '__main__':
    import video_lib as vl
    cmd, name = sys.argv[1], sys.argv[2]
    out = '%s/%s' % (WORK, name)
    os.makedirs(out, exist_ok=True)
    if cmd == 'voice':
        d = vl.synth(narration(name), '%s/voice' % WORK)
        print(json.dumps({k: d[k] for k in narration(name)}, indent=0))
        sys.exit(0)
    S = context(name)
    scenes = scenes_for(name, S)
    tl = vl.timeline(scenes, S.D)
    json.dump(tl, open(out + '/timeline.json', 'w'), indent=1)
    print('scenes: %s' % ', '.join('%s %.1f-%.1f' % (s['id'], s['start'], s['end']) for s in scenes))
    print('total %.1f s' % tl['total'])
    if cmd == 'preview':
        times = [float(x) for x in sys.argv[3:]]
        for p in vl.preview_frames(scenes, tl, times, out + '/preview'):
            print(p)
    elif cmd == 'sound':
        vl.mix(tl, '%s/voice' % WORK, out + '/sound')
    elif cmd == 'build':
        title = TITLES[name]
        wav = vl.mix(tl, '%s/voice' % WORK, out + '/sound')
        t0 = time.time()
        vl.encode(scenes, tl, out + '/video_only.mp4')
        vl.mux(out + '/video_only.mp4', wav, '%s/%s.mp4' % (out, title))
        print('built %s in %.0fs' % (title, time.time() - t0))
