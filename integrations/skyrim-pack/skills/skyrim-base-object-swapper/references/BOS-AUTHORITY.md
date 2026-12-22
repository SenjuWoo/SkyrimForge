# Base Object Swapper parser authority

Read from source at BOS 4.0.0 (`eb604b93a769b16b2508feb1b887a00ea0db5c93`), 3.5.0
(`c0b9c093aa6260fd9b68beddea411db97f585ea2`) and 3.4.1. MIT before 3.5.0, GPL-3.0 from 3.5.0.

| Subject | 3.4.1 and 3.5.0 | 4.0.0 |
|---|---|---|
| Config folder | `Data\` root | `Data\BaseObjectSwapper\`, no subfolders |
| Old files | not applicable | ignored; in-game warning only while the new folder is empty |
| Sections | `[Forms]`, `[References]`, `[Transforms]`, `[Properties]` | unchanged |
| Row | fields split on `\|` | unchanged |
| Conditions | `,` any, `-` exclude | adds `A+B` groups, `*part`, FormLists; `NONE` and blanks are skipped |

- Swap field (field 2 of `[Forms]`/`[References]`): split on every comma into swap candidates (`GetSwapFormID`).
- Property field: split with `,\s*(?![^()]*\))`, so commas and spaces inside parentheses are safe; each number goes
  through `std::stof`, which skips leading spaces and throws on text.
- Alphabetical priority picks the winning config, not whether its coordinates or conditions are right.
