# Changelog

## [0.6.0](https://github.com/AtaCanYmc/stock-fetcher/compare/stock-fetcher-v0.5.0...stock-fetcher-v0.6.0) (2026-12-26)


### Features

* prepare public interfaces and release checks for v1.0 ([0b735bd](https://github.com/AtaCanYmc/stock-fetcher/commit/0b735bde045faed3225d42af415139975025e188))


### Bug Fixes

* improve Wikimedia, Flickr, and Openverse client reliability ([#14](https://github.com/AtaCanYmc/stock-fetcher/issues/14)) ([148b53f](https://github.com/AtaCanYmc/stock-fetcher/commit/148b53f0c5b68093114b473eadd8f799a86f1f95))
* **security:** use per-instance HMAC-SHA256 for rate limiter scope keys ([#18](https://github.com/AtaCanYmc/stock-fetcher/issues/18)) ([e648520](https://github.com/AtaCanYmc/stock-fetcher/commit/e6485208cc3de3df443d7d0f577413be5fabfc69))


### Documentation

* rebuild roadmap around open work ([#13](https://github.com/AtaCanYmc/stock-fetcher/issues/13)) ([883e3b7](https://github.com/AtaCanYmc/stock-fetcher/commit/883e3b713ad3b02ec7b675d9d5ff46347828cf64))
* refresh docs, roadmap, and add agent marketplace configs ([#16](https://github.com/AtaCanYmc/stock-fetcher/issues/16)) ([304e133](https://github.com/AtaCanYmc/stock-fetcher/commit/304e133c8e69b28c4d1397aef390f8b622be6640))
* rewrite README, add SDK guide, and redesign project site ([#11](https://github.com/AtaCanYmc/stock-fetcher/issues/11)) ([09b462b](https://github.com/AtaCanYmc/stock-fetcher/commit/09b462bf720fd4ac97a44cf50cd336fb4a59d85c))
* **site:** use the custom domain in canonical URLs ([#12](https://github.com/AtaCanYmc/stock-fetcher/issues/12)) ([c77b91a](https://github.com/AtaCanYmc/stock-fetcher/commit/c77b91a22973bacd2c9e706f05fa87bca416d1c7))

## [0.5.0](https://github.com/AtaCanYmc/stock-fetcher/compare/stock-fetcher-v0.4.0...stock-fetcher-v0.5.0) (2026-12-14)


### Features

* **cache:** enhance caching mechanism to honor Cache-Control headers and support API key-specific cache keys ([53a5c99](https://github.com/AtaCanYmc/stock-fetcher/commit/53a5c992e68b18f50abd3858119341350fc4a1f7))
* **ci:** add smoke tests for MCP stdio and update dependencies ([f118c8e](https://github.com/AtaCanYmc/stock-fetcher/commit/f118c8ee38bc4ea4685ae9d31cbff4fbb87e0cd5))
* **collection:** add stock-fetcher API collection with multiple providers and example requests ([adbe99e](https://github.com/AtaCanYmc/stock-fetcher/commit/adbe99e1781cc59fcdeb0ffb9a177314d12ac2e6))
* **docs:** add provider plugin validation checklist and provider matrix reference ([e90f043](https://github.com/AtaCanYmc/stock-fetcher/commit/e90f043c9b61db2759144ef5e566bc178c374c0e))
* **docs:** enhance documentation with new command examples and validation details ([70bb43d](https://github.com/AtaCanYmc/stock-fetcher/commit/70bb43dda7031c893534bf3012680860a1cb3467))
* **docs:** expand CLI and MCP manuals with comprehensive search examples and response formats ([5dabc10](https://github.com/AtaCanYmc/stock-fetcher/commit/5dabc102c9ac4d55275f9a9b285b1c38f2a13b00))
* **download:** enhance image download process with atomic file replacement and improved error handling ([64ccae6](https://github.com/AtaCanYmc/stock-fetcher/commit/64ccae65b17f65abc05e959b11ee1d02a56f3872))
* **makefile:** enhance Makefile for improved development setup and commands ([bced15b](https://github.com/AtaCanYmc/stock-fetcher/commit/bced15bc24f6a9ac0eaa267467a07f108ba5a1e3))
* **metadata:** update descriptions to reflect stock and openly licensed image support, add license and attribution fields to StockImage model ([b97bf84](https://github.com/AtaCanYmc/stock-fetcher/commit/b97bf84f4706c82fca9d0173231968081a3b45f4))
* **pagination:** unify pagination handling across providers with improved cursor and offset logic ([63132d1](https://github.com/AtaCanYmc/stock-fetcher/commit/63132d1b2cb6672b27676eff1e925ef746748e32))
* **pexels:** implement PexelsWebClient for keyless web search and enhance PexelsClient to utilize it ([e7f251e](https://github.com/AtaCanYmc/stock-fetcher/commit/e7f251e519caa3623a5abb790b1d3d683e1b8e88))
* **pexels:** update web client to support keyless search routes and enhance error handling ([a39095b](https://github.com/AtaCanYmc/stock-fetcher/commit/a39095b14ee6c22cfbba085f679b7500b1a9aaa6))
* **pixabay, unsplash:** implement web client support for keyless searches and enhance error handling ([4d73686](https://github.com/AtaCanYmc/stock-fetcher/commit/4d736863815dc9c5c26875be10a5762f131bbfb0))
* **pre-commit:** update ruff version to v0.17.7 and align configuration with pyproject.toml ([e9e9701](https://github.com/AtaCanYmc/stock-fetcher/commit/e9e970131c83720d2525c1320d503fd1931d9c69))
* **provider:** implement provider plugin architecture and enhance client classes for improved search functionality ([eb1cdf8](https://github.com/AtaCanYmc/stock-fetcher/commit/eb1cdf8456019ffe4e9db8158b7f2e59e58fe493))
* **rate-limit:** implement credential-scoped quota isolation and enhanced Retry-After parsing ([aa1d025](https://github.com/AtaCanYmc/stock-fetcher/commit/aa1d025ffac984a2e695d17179c4a01965ed3aa2))
* **search:** implement detailed multi-provider search outcomes with status reporting ([21815e9](https://github.com/AtaCanYmc/stock-fetcher/commit/21815e9c1967d257ab618a032bd39d63407bca58))
* **site:** redesign the project showcase and reference ([17a2744](https://github.com/AtaCanYmc/stock-fetcher/commit/17a27442b0cfc09374d23657b3c63192173f31ef))


### Bug Fixes

* **security:** replace URL substring checks with parsed host validation ([b78404d](https://github.com/AtaCanYmc/stock-fetcher/commit/b78404db884001a7783fb162b52782483dc2b597))
* **site:** clarify license availability in link previews ([4b9d525](https://github.com/AtaCanYmc/stock-fetcher/commit/4b9d525dac4be2ca0a5c209812b232eca2e80f3f))


### Documentation

* add AGENTS.md for project overview and setup instructions ([492d294](https://github.com/AtaCanYmc/stock-fetcher/commit/492d294dbecdb9d78b86808b2b82a5edf035cc78))
* add PyPI version badge to README ([41c840a](https://github.com/AtaCanYmc/stock-fetcher/commit/41c840aa570e42e961dc41806070bc9208e4b0d6))
* **api_keys_guide:** update Pexels API key information and provide alternatives for image search ([b23bfd2](https://github.com/AtaCanYmc/stock-fetcher/commit/b23bfd2daac8f3b13b6981471217f9fba4ea83c0))
* update ROADMAP.md with next maintenance and feature cycles ([96dad02](https://github.com/AtaCanYmc/stock-fetcher/commit/96dad02c95092310e00f790eb8de974112341ee5))
* upgrade README diagrams with custom dark-themed SVGs ([efffee7](https://github.com/AtaCanYmc/stock-fetcher/commit/efffee7e281007e5ce46a9df7910d17943b0bac3))

## [0.4.0](https://github.com/AtaCanYmc/stock-fetcher/compare/stock-fetcher-v0.3.0...stock-fetcher-v0.4.0) (2026-11-20)


### Features

* **ci:** configure release-please to update website version tags ([9fcafe1](https://github.com/AtaCanYmc/stock-fetcher/commit/9fcafe1a54ea5a1000ed4bf307afa1b4e7b3d87d))
* implement deterministic pagination cursors and adaptive rate limiting ([8d20fe2](https://github.com/AtaCanYmc/stock-fetcher/commit/8d20fe24bee1786bfaf94f5aef18f9e9fc4b5a6e))
* **providers:** add Wikimedia Commons and Openverse client integrations ([a0eef57](https://github.com/AtaCanYmc/stock-fetcher/commit/a0eef57d87650ed72e845b8027562912817a2911))
* **seo:** add sitemap.xml, robots.txt, llms.txt, OpenGraph, and Schema.org structured data across all site pages ([d1946b0](https://github.com/AtaCanYmc/stock-fetcher/commit/d1946b0846d4d07ecacaa6ad9473e2b79f82b203))
* **showcase:** add Apple-inspired GitHub Pages showcase with live CLI simulation and real asset gallery ([fb69d8c](https://github.com/AtaCanYmc/stock-fetcher/commit/fb69d8c219bfe813170cfe79166218c3ece69c0d))
* **site:** convert documentation guides to native HTML pages with unified navigation ([6c5955a](https://github.com/AtaCanYmc/stock-fetcher/commit/6c5955a92c80ffffdbb6ba1f5a4237785fa004d8))


### Bug Fixes

* **ci:** split pages workflow into separate build and deploy jobs ([fd10381](https://github.com/AtaCanYmc/stock-fetcher/commit/fd10381c216f9d68a2e9ac1e155f18b7bb14d945))
* **security:** resolve CodeQL URL sanitization alerts and declare workflow permissions ([d2fc925](https://github.com/AtaCanYmc/stock-fetcher/commit/d2fc9255c8c41fadec7ef43f094fe01aa0dd35f5))
* **security:** resolve SSRF risks, credential leakage, and unsafe file handling ([19779a7](https://github.com/AtaCanYmc/stock-fetcher/commit/19779a714464e09006ea08a3230aa6bf84322b2c))


### Documentation

* add comprehensive API keys guide and CLI configuration manual ([bf66530](https://github.com/AtaCanYmc/stock-fetcher/commit/bf66530813c1ad0f87c1d3c31d6aef682d89bc99))
* add Homebrew tap badge to README ([2764719](https://github.com/AtaCanYmc/stock-fetcher/commit/2764719892a28f8885aebb7ba3827b0ab03e727b))
* polish documentation and governance files via well-document ([32ba897](https://github.com/AtaCanYmc/stock-fetcher/commit/32ba8976feeb31f225681fbc11497d1ae26d34ea))

## [0.3.0](https://github.com/AtaCanYmc/stock-fetcher/compare/stock-fetcher-v0.2.0...stock-fetcher-v0.3.0) (2026-11-18)


### Features

* add configuration files for editor, attributes, and workflows ([28c783e](https://github.com/AtaCanYmc/stock-fetcher/commit/28c783e68bcc652961f27ef1e65c91a477036265))
* add examples ([bd807b6](https://github.com/AtaCanYmc/stock-fetcher/commit/bd807b64ca06401c56f1f00b1debf0fc6e0cbfe4))
* add examples ([d201953](https://github.com/AtaCanYmc/stock-fetcher/commit/d20195310e0d3bd83a88f071c1b7396dd3e6b712))
* add release management configuration and update CI workflows ([2038645](https://github.com/AtaCanYmc/stock-fetcher/commit/2038645121c215fe8629405b711be44b30013af6))
* enhance CLI usage examples and improve command documentation ([01c0435](https://github.com/AtaCanYmc/stock-fetcher/commit/01c043544771e503e54e42a3eddbc42010a9c5fd))
* enhance image fetching clients with input sanitization and error handling ([06e8d90](https://github.com/AtaCanYmc/stock-fetcher/commit/06e8d9072b167382da383039430098e90e54ec13))
* implement asynchronous image fetching with caching support and structured response models ([668a6f4](https://github.com/AtaCanYmc/stock-fetcher/commit/668a6f4f16fe389fe8be81db2fd92f5acbff364a))
* update Homebrew installation instructions for clarity and streamline installation process ([34759bc](https://github.com/AtaCanYmc/stock-fetcher/commit/34759bc06ed78879303d65f308c459b3b0782d62))
* update installation instructions for Homebrew and add stock-fetcher formula ([a3eae96](https://github.com/AtaCanYmc/stock-fetcher/commit/a3eae962d62d287a80e1698e158cb9e540b8d141))
* update package ([09b9f6a](https://github.com/AtaCanYmc/stock-fetcher/commit/09b9f6a989de1c2430303cd96672b5f66fd5eea8))
* use github workflows ([b1a0005](https://github.com/AtaCanYmc/stock-fetcher/commit/b1a0005c2b3bbf104940d61866a25ef1f13095a0))
* use precommit ([cf45a17](https://github.com/AtaCanYmc/stock-fetcher/commit/cf45a17045764a10b8433184b9dc82c4c228e0f0))


### Documentation

* add manuals ([f05049e](https://github.com/AtaCanYmc/stock-fetcher/commit/f05049e222524690c7107ebbef76122edcd7c990))
* add manuals ([593e546](https://github.com/AtaCanYmc/stock-fetcher/commit/593e54693cca340303d37abb7cf4cad27b82926e))
