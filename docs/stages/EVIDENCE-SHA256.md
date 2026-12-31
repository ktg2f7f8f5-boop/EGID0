# Fingerprints of the raw results

The raw results are kept privately and are not in this public repository. What stands here is one SHA-256 for each set of them: the fingerprint of a list that names every file of the set with its own SHA-256 (`sha256sum`, sorted by name).
Whoever is given the files can make the list again and compare. A fingerprint proves that the files are the same ones as on 31 December 2026, and nothing about what stands in them. It was made on that day, also for the older sets.

Stages 09 to 19 name their files one by one on their own pages.

| Set | Files | SHA-256 of its list |
|---|---|---|
| Stage 01, raw results | 49 | `16716431917bf0f1036ceab76a6e225f7341b48978de8d9f7043a08fe975d667` |
| Stage 02, raw results | 16 | `e25a9152fc66bba56a07fd1650c12aeeba7d0b46f66a3518b9ac8e0d33cbe2fe` |
| Stage 03, raw results | 19 | `4f703c4a6adfb1492af054a9f3efabf5c4214dd44779ef3b4ffa54315de31bd0` |
| Stage 04, raw results | 18 | `4917ebadf5b896c46daf731d1e44d0086d44b5a1f1b88214ecaeceec169dc4ac` |
| Stage 05, raw results | 2 | `ec8ecf78a57383a6bd3ae2dde18fe9f739aba39734f233df99a443811da3aea8` |
| Stage 06, raw results | 12 | `be5208073901a91fee24f0137f1d0a816ce8abd0e8ca6c2ebda4643ea5117355` |
| Stage 07, raw results | 101 | `b4b4c027fd005bdfd9d9a4810d4b46379b54496dad567c9593539d9bf687359a` |
| Stage 20, on the version before it (`90b6450b`) | 21 | `50d9d153aae2bef1f2949348a4642433e7764084b8c7b31fc67161f6d3393e48` |
| Stage 20, full run on `e3940088` | 212 | `5f0bd7a9852f77767eac8736515add300fc08867d21a27a2634ace7192c8820d` |
| Stage 20, upgrade from the version before it | 8 | `dcd6f8754284e74d066b6de20f58e6c74cdb50a72fcfec33c44204220745f3a0` |
| What a suite prints (PR #170), upgrade on `c9aab6ad` | 8 | `9d41b5ee347277eae2bd501569267bbe8bc04a0d5fd870e36e50519fd7a55486` |
| Stage 21, full run on `25228833` | 75 | `831b79df931b5ce192f8b47ccc680d4562296835847a18f47b02daa390d58e39` |
| Stage 21, upgrade | 8 | `36ee287f876f52271b72db4cf8c43a72334cba81b90781b3edb1c2c8cc9cb840` |
| Stage 22, full run on `eeed9157` | 95 | `0391c48db1becb6e027d690801680da63ebc4fc4ccd174bd04e166224b356936` |
| Stage 22, upgrade | 8 | `0896de0fa14ea87de7ec31763a647c78468621f33cf7895a6c791737870adbfc` |
| Stage 23, full run on `9ec36435` | 82 | `a0bd3385ac787b7dbc803b53a747ca62d84e916db1367a43e831c8ed4c5c70af` |
| Stage 23, upgrade | 8 | `420051288e9ad47bc4da89ba8076172effe415286231dd9f3d25b38c7e54d4d2` |
| The core after stage 23 (`7a0acee8`), upgrade | 8 | `a6a5305f3cadbffb1f95bff3361e4934b56fe0b11f8606395d62662c32dd4dfd` |
| Stage 24, the new tests on the version before it (`7a0acee8`) | 4 | `c608c859fc3c1438fe1392ba903d952318e4154a4c58bba650fc9a2ffdd17d79` |
| Stage 24, the new tests with one protection switched off | 4 | `7aadc25236a9e8dc23f06b669f6bb09fab368d7027a4b2a1772ba48130728c5a` |
| Stage 24, the new tests on `8e022aca` | 15 | `b09ae8f349fcc8ec652c789398deeff02a3499615456c95ca04e9774f53e02c8` |

The full run of the last commit of stage 24 is named in its pull request, because a commit cannot name its own results.

`owner_upgrade_acceptance` is **not called by GitHub's checks**. An upgrade needs a site with the older version, and it is run by hand on a local bench. Its raw results are the ones named here.
