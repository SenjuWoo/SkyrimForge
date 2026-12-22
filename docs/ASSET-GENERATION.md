# Procedural assets and the free-tool map

Forge writes real Skyrim DDS textures with the Python standard library: no
paid tool, no external binary, no network. It converts finished art (a PNG from
an image editor, a render or an image model) and generates tileable patterns
when a plugin or NIF needs a texture that does not exist yet.

## What Forge generates

`forge texture-generate <kind> <output.dds>` writes a deterministic DDS with a
full mip chain:

| Kind | What it is | Useful for |
|---|---|---|
| `image` | a PNG you supply with `--source` | any painted, rendered or generated art |
| `solid` | one colour | placeholders, UI swatches, masks |
| `checker` | two-colour grid | UV/debug checks, tiling tests |
| `gradient` | vertical blend | skies, fades, masks |
| `noise` | seeded fBm value noise | grunge, terrain blends, roughness bases |
| `bricks` | offset rows with mortar | walls, floors, quick material studies |
| `normal` | tangent-space normal from an fBm height field | surface detail |

Formats: `bc7` (default; best quality, alpha included, Skyrim SE and AE), `bc3`
(DXT5, alpha, also loads in Skyrim LE; most of the game's own textures), `bc1` (DXT1, no alpha, half the memory), `rgba`
(A8R8G8B8, lossless). Sizes are powers of two from 8 to 16384, the Direct3D 11
limit; 1024 is the default. The same arguments produce the same bytes on every
machine. On an 8-core PC a 2048 BC7 texture takes 4 to 8 seconds. Patterns
tile without a seam. `texture-inspect` reads the header (DX10 included), mip
count and payload size of any DDS and warns about missing mips.

```powershell
forge texture-generate image mod/Textures/Clothes/dress.dds --source art/dress.png --approve
forge texture-generate image mod/Textures/Clothes/dress_n.dds --source art/dress_normal.png --approve
forge texture-generate bricks mod/Textures/Architecture/stone.dds --primary "#8a7f6a" --secondary "#3a352c" --preview mod/stone.png --approve
forge texture-generate normal mod/Textures/Architecture/stone_n.dds --strength 0.12 --flip-green --primary "#80808040" --approve
forge texture-inspect mod/Textures/Architecture/stone.dds
```

Notes that matter in practice:

- Skyrim reads DirectX normal maps (green points down): pass `--flip-green` to
  the `normal` kind. The `image` kind stores the PNG as it is.
- The alpha of a `_n` texture is the specular mask, not transparency. The
  `normal` kind takes it from `--primary "#RRGGBBAA"`.
- An output named `*_n.dds` or `*_msn.dds` gets normal-length correction in its
  mips.
- BC7 uses one block mode (mode 6): stronger than BC1 and BC3 on gradients, skin
  and normals, close to them where one 4x4 block holds several hues. `texconv`
  (MIT) searches every mode and also writes BC5 and BC6H.
- A file that loads is not a texture that looks right in game: check it there.

## Free tools for the gaps Forge does not fill

No step in this table needs a paid program. Forge never bundles these binaries;
they stay in the local tool vault with a SHA-256 pin, or the human runs them.

| Gap | Free tool | Licence | How it fits |
|---|---|---|---|
| Meshes, collision, rigs, NIF authoring | Blender + NIF exporter | GPL | Forge does not write meshes; export NIF, then `forge nif-info` and `forge nif-refs` check it and `nif-optimizer` converts |
| Hand painting, photo texturing | GIMP | GPL-3.0-or-later | save a PNG, then `forge texture-generate image` |
| Vector UI, icons, maps | any SVG editor or renderer | varies | export PNG, then `forge texture-generate image` |
| PBR channel synthesis (normal/roughness/AO from height) | Materialize | free | Forge's `normal` kind is a rough stand-in |
| BC5/BC6H, exhaustive BC7, colour-space conversion | texconv (DirectXTex) | MIT | pinned tool-vault capability |
| Asset optimisation, texture/archive normalisation | Cathedral Assets Optimizer | MPL-2.0 | pinned tool-vault capability |
| NIF conversion and cleanup | SSE NIF Optimizer | GPL-3.0 | pinned tool-vault capability |
| Audio editing, cleanup, mixing | Audacity | GPL | source audio; Forge inspects and packs FUZ |
| Audio conversion and loudness | FFmpeg | LGPL-2.1-or-later | WAV prep before `xWMAEncode` |
| WAV to XWM | xWMAEncode | free Microsoft SDK tool | pinned `audio.xwma.encode` |
| Lip-sync generation | FaceFXWrapper | free community tool | pinned `audio.lip.generate` |
| BSA/BA2 packing | BSArch | MPL-2.0 | pinned `archive.bsa.*` |
| Records, conflict checks | xEdit / SSEEdit | free, open source | Forge drives fixed scripts only |

The full licence and hash record lives in `references/TOOL-CATALOG.json`; query
`forge tool-resolve <capability>` before assuming a binary exists.

## Licence position

Textures produced by `texture-generate` are original output of this repository's
code — no third-party art is copied, and no licence from a paid product is
involved. Third-party tools are never redistributed with Forge, a FOMOD, a
GitHub release or a Nexus archive. The only paid software in the whole workflow
is Skyrim itself and the Creation Kit that ships with it.

## For agents

1. `forge capabilities` — confirm `asset.texture` is `direct` on this install.
2. `forge texture-generate … --approve` — write only inside the workspace.
3. `forge texture-inspect` — prove the header and mip chain.
4. Package through `forge release-build` / `forge fomod-build`; never hand-write
   DDS bytes or shell out to a paid converter.
