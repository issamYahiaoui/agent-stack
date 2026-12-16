# [0.18.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.17.0...v0.18.0) (2026-12-16)


### Features

* **stubs:** python -m stack_stubs all runs every service stub in one container ([6ae38f0](https://github.com/issamYahiaoui/agent-stack/commit/6ae38f09b07fe4be44af887dca60df97c206d7ab))
* **worker:** the live stack, the tour's endpoints forwarded to a Cloudflare Container ([519db0e](https://github.com/issamYahiaoui/agent-stack/commit/519db0ea7d09cfbc7bd1664cb60426140b936ab2))

# [0.17.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.16.0...v0.17.0) (2026-12-15)


### Features

* **bench:** make bench-compose times docker compose up to a passing smoke test ([c0782eb](https://github.com/issamYahiaoui/agent-stack/commit/c0782ebed426daa9aab90009c17f02ec2723fad7))

# [0.16.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.15.0...v0.16.0) (2026-12-14)


### Features

* **cli:** structured JSON log lines on stderr, each with its trace id ([bd1919f](https://github.com/issamYahiaoui/agent-stack/commit/bd1919f6705d7b1a8b499a583f9ee6afa338a065))
* **ops:** a Loki panel of every service's log lines, linked to the trace ([6419952](https://github.com/issamYahiaoui/agent-stack/commit/64199528a10a863103762a1a2792be4d9cad7f67))
* **stubs:** every stub logs JSON lines under the caller's trace ([4938a80](https://github.com/issamYahiaoui/agent-stack/commit/4938a801597b243dbb52df32008023ea16c8c710))

# [0.15.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.14.0...v0.15.0) (2026-12-11)


### Bug Fixes

* **stubs:** a failed tool call is an error span with its error type ([d11b16e](https://github.com/issamYahiaoui/agent-stack/commit/d11b16e3a1c868d12b024c3826791fa7f2f30db7))


### Features

* **cli:** the tour checks that Beacon counted its runs in the span metrics ([0e05602](https://github.com/issamYahiaoui/agent-stack/commit/0e05602cbdafdef7e80dd01bc09a0e5788ec490f))
* **ops:** dashboard panels for agent run latency and tool error rate ([2ea699e](https://github.com/issamYahiaoui/agent-stack/commit/2ea699e29c7281f718338427172202db33911706))

# [0.14.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.13.0...v0.14.0) (2026-12-10)


### Features

* make record re-records the tour cassette from a real provider ([8fb27ae](https://github.com/issamYahiaoui/agent-stack/commit/8fb27aedb772323809bedf3f808a90b7809190a3))
* **stubs:** Tape records from a real provider when given its URL and key ([ced6660](https://github.com/issamYahiaoui/agent-stack/commit/ced6660048c531557e95e2fc42c46124d80b476f))

# [0.13.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.12.0...v0.13.0) (2026-12-09)


### Bug Fixes

* **cli:** show Shootout's reason when a run is refused ([e6c6975](https://github.com/issamYahiaoui/agent-stack/commit/e6c6975ab43454759191ec71dd9a2993cd9b12b0))
* **make:** keep Beacon up until Trail has sent its evaluation events ([ac49874](https://github.com/issamYahiaoui/agent-stack/commit/ac498740cd9f7e993e4ca933dd99c3f5c4f5a2f3))


### Features

* **cli:** stack evals checks Trail's evaluation events reached Beacon ([89efb49](https://github.com/issamYahiaoui/agent-stack/commit/89efb4932be0b5a8b76a2ff4411805a825d9f840))
* **cli:** stack tour --harness runs the tour through each harness side by side ([701a773](https://github.com/issamYahiaoui/agent-stack/commit/701a7731eff0c36b2ba3549691f857ac175e1080))
* **stubs:** Shootout stub knows its harness names and refuses others ([0d57ba3](https://github.com/issamYahiaoui/agent-stack/commit/0d57ba36dc39b675cdea912ce1de5b9e6f240ad7))
* **trail:** send one gen_ai.evaluation.result event per assertion to Beacon ([c90dab0](https://github.com/issamYahiaoui/agent-stack/commit/c90dab09549ee9b8849c823e97125d8bfb8b1da3))

# [0.12.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.11.0...v0.12.0) (2026-12-07)


### Features

* **cli:** stack approve, stack refuse and stack approvals ([c138c9e](https://github.com/issamYahiaoui/agent-stack/commit/c138c9ede60d410a02f3aa138be5bf77242c089e))
* **compose:** choose the Countersign approver with COUNTERSIGN_APPROVER ([7de15a3](https://github.com/issamYahiaoui/agent-stack/commit/7de15a32fe90da3925041a210210bc83a373d941))
* **stubs:** hold destructive calls for a person with COUNTERSIGN_APPROVER=manual ([1a1b11f](https://github.com/issamYahiaoui/agent-stack/commit/1a1b11f27b2f950a7711844889cdc4730333f3b8))

# [0.11.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.10.0...v0.11.0) (2026-12-06)


### Features

* **site:** one violet accent for the primary button, current nav item and focus ring ([39b6576](https://github.com/issamYahiaoui/agent-stack/commit/39b6576116cefa2cfa2ac8e2dcf07ee83b87fbb6))

# [0.10.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.9.0...v0.10.0) (2026-12-04)


### Features

* **compose:** pin every sibling image to a released version ([caa984d](https://github.com/issamYahiaoui/agent-stack/commit/caa984d070881334cc365a4ab9a9dd42302a3a7d))

# [0.9.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.8.0...v0.9.0) (2026-12-03)


### Features

* **site:** link the Open Door playground from the index ([109e9c0](https://github.com/issamYahiaoui/agent-stack/commit/109e9c0a6bc0fc66d4085eebcc3c258a1d2ee8cf))

# [0.8.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.7.1...v0.8.0) (2026-12-03)


### Features

* **cli:** write the tour report as JSON and map it to the contract assumptions ([ba21494](https://github.com/issamYahiaoui/agent-stack/commit/ba2149436781392e068553c88a673b2d46105790))
* **compose:** make contract runs the real images and reports confirmed assumptions ([d94da13](https://github.com/issamYahiaoui/agent-stack/commit/d94da13540b015bb7d363fe9b8b07809018dc1b6))
* **site:** link the Beacon, Verdict and Thrift playgrounds ([7b920a8](https://github.com/issamYahiaoui/agent-stack/commit/7b920a8edaec585cb4ed66f4b21b8ce181b5d9ae))
* **site:** link the Verdict and Beacon playgrounds from the index ([c915541](https://github.com/issamYahiaoui/agent-stack/commit/c9155418c871dfae706273493c8c9673c352a9b0))

## [0.7.1](https://github.com/issamYahiaoui/agent-stack/compare/v0.7.0...v0.7.1) (2026-12-03)


### Bug Fixes

* **site:** align the dropdown arrow and give chips a control border ([5f0ceff](https://github.com/issamYahiaoui/agent-stack/commit/5f0ceffb5e48c1fd77a8f82a9eb1b5d6c0df6fa6))

# [0.7.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.6.0...v0.7.0) (2026-12-03)


### Features

* **site:** link six more playgrounds from the index ([e623d5f](https://github.com/issamYahiaoui/agent-stack/commit/e623d5f007a55f23c88ba0a470a484da3cedeacf))

# [0.6.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.5.0...v0.6.0) (2026-12-03)


### Features

* shared interface blocks and an icon theme switch ([15ee0b9](https://github.com/issamYahiaoui/agent-stack/commit/15ee0b916bd49f502329d7080db771f93313e6d7))

# [0.5.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.4.0...v0.5.0) (2026-12-03)


### Bug Fixes

* **site:** keep the hero buttons at their own height ([796c97b](https://github.com/issamYahiaoui/agent-stack/commit/796c97b4ee79a1c053c86db0080518ef60e929cb))


### Features

* **site:** show how the projects connect first, and drop the name effect ([2f90d65](https://github.com/issamYahiaoui/agent-stack/commit/2f90d65d558c2e28526449571088f08f0bdbfa8f))

# [0.4.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.3.0...v0.4.0) (2026-12-03)


### Features

* **site:** project icons, metadata pills and motion on the index ([168d9a1](https://github.com/issamYahiaoui/agent-stack/commit/168d9a19dfbdff19546ac83f630bfffd456c27ac))

# [0.3.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.2.0...v0.3.0) (2026-12-03)


### Features

* **site:** link the Shootout playground ([3bd0ecf](https://github.com/issamYahiaoui/agent-stack/commit/3bd0ecf963171a97bc3043071a1bf31b993f1f70))

# [0.2.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.1.3...v0.2.0) (2026-12-03)


### Bug Fixes

* **site:** shorten the name in the header ([163cef8](https://github.com/issamYahiaoui/agent-stack/commit/163cef87514d2f8eca789145cf9e54cb5c07b304))


### Features

* **site:** add an index of every project in a black and white design ([dcbbeea](https://github.com/issamYahiaoui/agent-stack/commit/dcbbeeae20e890b31efa512ebe05a5ed29a68e4f))

## [0.1.3](https://github.com/issamYahiaoui/agent-stack/compare/v0.1.2...v0.1.3) (2026-12-02)


### Bug Fixes

* **release:** do not persist the checkout token in the release job ([3a0322f](https://github.com/issamYahiaoui/agent-stack/commit/3a0322f9f1fde21f2b41a15b56d3a0ab9c4cb613))

## [0.1.2](https://github.com/issamYahiaoui/agent-stack/compare/v0.1.1...v0.1.2) (2026-12-02)


### Bug Fixes

* **ci:** retry each asset in the site smoke test ([a180552](https://github.com/issamYahiaoui/agent-stack/commit/a18055208c489a3d2c4dcfa8961ffe8a8718769d))

## [0.1.1](https://github.com/issamYahiaoui/agent-stack/compare/v0.1.0...v0.1.1) (2026-12-02)


### Bug Fixes

* **ci:** enable pnpm before the Cloudflare deploy step ([8726f12](https://github.com/issamYahiaoui/agent-stack/commit/8726f127b77d5b5ea35e45d73a42fc31ad538cae))

# [0.1.0](https://github.com/issamYahiaoui/agent-stack/compare/v0.0.0...v0.1.0) (2026-12-01)


### Features

* benchmark, stats table generator and VHS demo ([52bd0d7](https://github.com/issamYahiaoui/agent-stack/commit/52bd0d7ef373992682173c08712addc139ba6314))
* compose file wiring the sibling images, stub override and smoke test (M1) ([e81f874](https://github.com/issamYahiaoui/agent-stack/commit/e81f8749a387754610a547335b42692a360f3d76))
* stack CLI with smoke and tour checks, contract stubs for every sibling ([dc7502c](https://github.com/issamYahiaoui/agent-stack/commit/dc7502c8cc9b162e5a28a925648d0023a4106560))
* static Cloudflare site with deploy job and live smoke test ([67781bf](https://github.com/issamYahiaoui/agent-stack/commit/67781bfcb4943544c31844a3dd2689fdff2e9e91))

# Changelog

All notable changes are written here by semantic-release from the conventional commits on
`main`. Versions stay below 1.0.0 until the public API is stable.
