# post_steps (next-update S2)
Asserted steps that s2_fastbuild.sh runs on the FINAL ROM after s2_post.py, in name order: `python3 STEP final.gba final.gba`.
Each step exits non-zero, and writes nothing, if any check fails. Its RESULT lines are appended to post.out.
- `10_photo011_redcream.py`: Photo 011 red chili, cream bowls. Tile stream `photo011_redcream_lz.bin`
  (sha256 d7a0f33d…6726, 1064 of 1080 B, in place at 0x65F308) and palette 10 slots 12-15 = 0453/0CBB/199F/0000 at 0x65F760.
  This replaces the batch-3b red version (blue-grey bowl shade, slot 15 = 7F17) that s2_post.py writes.
- `20_suspend_file_2color.py`: title-screen / file-select quick-save prompt Option A.
  2-color FILE/digit tiles 10-16, tilemap unchanged. Source LZ `20_suspend_file_2color.lz.bin`
  (sha256 d2e66d6241a5477b…4209, 1352 of 1422 B, VRAM-safe min displacement 2). Writes the in-place
  stream at 0x088FA308 and the LIVE title-archive block 1 the loader actually uses (archive
  0x088F6B3C + literal 0x080DC91C; first 0x2000 bytes, logo tiles after that kept). Overlay
  `2filemessagebg.bin` is left unchanged so title_logo.py / s2_post.py keep their packed-size
  offsets; this post_step patches both copies on the final ROM.
- `21_suspend_yesno_2color.py`: title-screen / file-select quick-save prompt YES/NO 2-color recolor
, same treatment as Option A FILE tiles. No new art; tilemap unchanged.
  Source LZ `21_suspend_yesno_2color.lz.bin` (sha256 55d0a516e7b8d53f…56f8, 1276 of 1422 B,
  VRAM-safe min displacement 2). Recolor: keep indices 0/1/2; letter antialias 3–5 and gray 14
  become ink (2); selected-button fill 6 becomes box background (1). Tiles 48–53, 55–56, 59–60
  change; 54/57/58/61 were already index 1. Writes the in-place stream at 0x088FA308 and the
  LIVE title-archive block 1 (archive 0x088F6B3C + literal 0x080DC91C; first 0x2000 bytes, logo
  tiles after that kept). Overlay `2filemessagebg.bin` is left unchanged; this post_step patches
  both copies on the final ROM after step 20.
