# Mixing and playback review

[简体中文](../mixing.md) · [Home](../../README.md) · [Sound design](design.md) · [Local tools](tools.md)

## Decide what leads each passage

Watch at normal speed, then listen without picture. Name a testable issue in one sentence, such as “The drum attack covers the first syllable of the brand name.” Compare edits before reaching for a plug-in. Keep the original picture, tracks, untreated sources and a version you can return to.

1. **Dialogue and narration.** Protect consonants, breaths and line endings. Listen for changes in noise floor or room perspective across cuts. Borrow clean room tone from the same location to bridge gaps. Test noise reduction on a short passage with sibilants, breath and a pause. Match levels and back off if you hear watery artifacts, hollow tails or blurred diction. Check sync and phase before choosing between microphones.
2. **Music under speech.** Ease the lead or drums down ahead of a key word, then recover along the musical phrase once the sentence ends. Start with clip gain and volume envelopes. If masking happens only when one instrument enters, reduce that stem or try narrow-band dynamic processing. Listen through a full paragraph so the music does not surge in every pause. Without stems, ride the accompaniment locally. Check any [estimated stems](separate.md) for artifacts.
3. **Impact and bass.** Give one layer the attack and another the weight. Align related hits, then fold to mono. If adding bass thins the result, check timing, polarity and duration. Mute the extra low end and listen again. Preserve a midrange texture that still reads on small speakers.
4. **Depth and space.** Favor direct sound in close shots and room reflections in wide shots. Let an offscreen action decay naturally. As locations change, let the previous tail give way to the next foreground sound. Adjustable reverb sends help maintain different distances.

## Review the mix

- Solo the suspect track through both sides of the edit, then restore the full mix. Check word attacks, impact lead-ins, reverb tails, loops and both ends of the film. Listen for clicks, doubled events, pumping, wind noise, clipped decays and swapped channels.
- Match perceived levels for before-and-after comparisons. Check quietly and in mono. Report a simulated fold-down separately from any playback on a real phone or speaker. Negative correlation warrants listening for cancellation before changing polarity.
- Follow the delivery spec for loudness, peaks, channel layout, sample rate and bit depth. If no spec is supplied, preserve dynamics and headroom and report actual measurements. The renderer's audition ceiling is an internal setting. Measure integrated loudness over the whole deliverable. For short effects, judge the transient and decay first. Gated readings can be null. Never add LUFS values from separate tracks.
- For a global level change, subtract measured loudness from the target. Add that gain to the measured true peak to predict any overrun. Decide whether to adjust dynamics, tame individual peaks or thin the arrangement. Keep a version without limiting.
- Measure the actual encoded file again after lossy compression. Check loudness, true peak, duration, picture sync, opening and ending. Compare summed stems against the matching reference mix and account for bus processing.

## Review a Foley revision in three passes

1. **Base only**. Locate protected lines, production calls and rhythmic accents. Which gaps need filling?
2. **Effects only**. Listen for direction, material and distance. Check generated takes for stray voices, hard edits, repeated hits and seams. Play estimated offscreen impacts against the last visible action.
3. **Full mix**. Loop a moment and switch the effects in and out. If drums mask a bite, try separating the attacks, reducing a competing frequency or dipping the score briefly. If added sound weakens a line or a comic pause, remove the least important layer. Watch the whole gesture again at speed.

The [local comparison page](tools.md) keeps the playhead position. A sample sum check verifies only the file relationship. If the same base is already in the project, add only the missing effects and recheck gain and routing.

## Preserve editable controls

Keep clip gain, automation, effects and routing in Fairlight when the editor needs to revise them. Offline WAVs work well for previews, sync checks, individual cues and handoff. A package only measures the audio it contains. Review the [Resolve timeline](resolve.md) separately when existing music, production sound or bus processing contributes to the final mix.
