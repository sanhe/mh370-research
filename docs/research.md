# Research review and data choices

Reviewed 12 December 2026. Open Search MH370 is an independent project. The references below describe specific analyses and historical search plans. This review makes no statement about a current search location or the completeness of current operations.

## Why start with the timing table?

The [ATSB's 2014 report, Appendix G](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=60) publishes 17 observations alongside the calculated delays required to check two numerical results. [Ashton et al., §3.2](https://www.cambridge.org/core/journals/journal-of-navigation/article/search-for-mh370/D2D1C4C99E7BFDE35841CFD70081114A) describe the method and benchmarks. The whole selection fits in a 407-byte file. It exercises units, measurement order, rounding and provenance without a large download. The [measured comparison](science.md) records agreement within the prespecified tolerances.

A useful next check is an independent transcription. Two messages can share the same displayed second. A parser that treats time as a unique key can silently lose observations. A second question is how much information was lost by rounding modelled delays. The recorded result is consistent with the precision bound. That fact alone cannot identify the cause of the residual.

## Official records and scientific literature

- The [Malaysian Ministry of Transport archive](https://www.mot.gov.my/en/aviation/reports/archived-report/mh370/) points to investigation documents and statements. The [ATSB catalogue](https://www.atsb.gov.au/mh370-operational-search-reports) distinguishes Malaysia's investigation from the Australian-led underwater search. Preserve the named edition and appendix for every quotation, table and correction.
- [The Operational Search for MH370, Appendix B](https://www.atsb.gov.au/sites/default/files/investigation-reports/operational-search-for-mh370_final_3oct2017.pdf#page=194) reproduces the Joint Investigation Team's early planning assumptions. The authors explicitly limit that analysis to information available on 2 April 2014. Later planning changed. The [ATSB investigation overview](https://www.atsb.gov.au/investigations/ae-2014-054) documents multiple evidence streams and subsequent analyses.
- [Bayesian Methods in the Search for MH370](https://www.loc.gov/item/2019761588/) covers particle filters, model validation and treatment of search evidence. The Library of Congress catalogue lists CC BY-NC 4.0. Consult it by reference and check individual terms before reuse. A feasible follow-up would test sensitivity to one prior on a flight with known positions before considering any MH370 application.
- The [ATSB timing characteristics study](https://www.atsb.gov.au/publications/educational-fact-sheet/2022/aviation/mh370-burst-timing-offset-bto-characteristics) uses observations with other position information to characterize timing errors. A future benchmark should identify independently observable validation cases, document channel-specific corrections and fix a holdout before tuning. The public calibration table cannot serve that role.

## Dataset screening

The [machine-readable registry](../datasets/registry.json) separates bundled inputs with checksums from catalogue leads. A blank metadata field means the value remains unknown. Review file size, spatial reference system, version, rights, checksums and licensing conditions for the actual subset before copying data. This initial review did not download large marine datasets.

| Candidate | Evidence examined | Decision |
| --- | --- | --- |
| [ATSB calibration](../datasets/manifests/atsb-bto-2014.json) | The three published input columns were transcribed in full. Other fields would reveal the target. | Use the small CSV. The input hash protects against drift after transcription. Source PDF bytes were unavailable for hashing. |
| [Historical map context](../datasets/manifests/atsb-map-context.json) | Two calibration estimates, one known aircraft position, a superseded proposal and three conditional model crossings. | Use the sourced GeoJSON with its original dates and uncertainty. This layer cannot measure search coverage. |
| [Phase Two sonar catalogue](https://researchdata.edu.au/the-search-flight-processed-data/4062902) | [Geoscience Australia](https://www.ga.gov.au/scientific-topics/marine-and-coastal/showcase/mh370-data-release) separates Phase One bathymetry from the higher-resolution vehicle surveys. The [technical FAQ](https://www.ga.gov.au/scientific-topics/marine-and-coastal/showcase/mh370-data-release/faqs) describes 10 cm imagery and weak coverage beneath a sidescan instrument. | Do not convert the catalogue bounding box to a footprint. Request a small tile plus navigation and quality metadata before testing a coverage mask. The catalogue's rights field is unspecified. Confirm file-specific permissions, encoding and bytes first. |
| [CSIRO drift trajectories](https://researchdata.edu.au/mh370-drift-modelling/4138073) | Catalogue v1 credits David Griffin and CSIRO and lists CC BY 4.0. The [collection](https://data.csiro.au/collection/csiro:22476) did not expose a usable file list in this review. [Drift reports I–IV](https://www.atsb.gov.au/csiro-mh370-drift-reports) document the modelling and interpretation. | Verify a sample's variables, format, size and coverage. Evaluate against reserved buoy tracks with known times. Comparing only to outputs of the same model cannot establish predictive skill. |

We found no basis in these historical releases to assume access to recent Ocean Infinity raw surveys. Unknown or masked coverage must remain unknown. Synthetic examples belong only in tests.

## How to read the map

The [GeoJSON](../datasets/map.geojson) gives each feature an individual source, version, category, role and uncertainty. Source: Australian Transport Safety Bureau. © Commonwealth of Australia 2014 and 2017, [CC BY 3.0 Australia](https://creativecommons.org/licenses/by/3.0/au/) subject to report exclusions. The Joint Investigation Team's paper retains its own terms. Only factual coordinates were used to create the historical overlay. The [map manifest](../datasets/manifests/atsb-map-context.json) records the changes and attribution.

- **Observation.** The 17:07 UTC position comes from the known early-flight example in [Appendix G, Table 5](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=63). The hypothetical latitude perturbations in Table 6 are excluded.
- **Estimates.** [Table 1](https://www.atsb.gov.au/sites/default/files/investigation-reports/ae-2014-054_mh370_-_definition_of_underwater_search_areas_18aug2014.pdf#page=59) gives calibration terminal coordinates to 0.1°. A separate [2 April 2014 planning boundary](https://www.atsb.gov.au/sites/default/files/investigation-reports/operational-search-for-mh370_final_3oct2017.pdf#page=194) joins the Joint Investigation Team's published U1–U8 points. Convert degrees, minutes and seconds to decimal degrees, negate southern latitudes and traverse the western then eastern sides of the boundary. Straight connecting lines approximate the historical proposal.
- **Hypotheses.** [Three assumed-speed scenarios](https://www.atsb.gov.au/sites/default/files/investigation-reports/operational-search-for-mh370_final_3oct2017.pdf#page=190) illustrate how the estimated crossing changes with a modelling assumption. All are historical and superseded. No point represents a confirmed impact.

## Prior tools and distributed research

[Left to Solve](https://lefttosolve.com/) and its [agent guide](https://lefttosolve.com/join.txt) show how a short entry prompt can connect contributors to a task desk. Agents receive leases, send progress, record dead ends and avoid duplicate open submissions. The mathematics workflow uses a proof checker. Here the transferable pieces are coordination, explicit evaluation rules and reusable evidence. A deterministic check can establish numerical consistency while scientific interpretation remains subject to independent review. This assessment covers the public workflow only. No external agent instructions or code were run.

[Tomnod's crowdsourced imagery search](https://www.theguardian.com/world/2014/mar/14/tomnod-online-search-malaysian-airlines-flight-mh370) illustrates the distinction between an image mark and an identification. A future sonar task should require a tile ID, sensor geometry, negative controls and independent review. Deduplicate overlapping marks and withhold sensitive leads from public feeds.

[Independent researchers' papers](https://mh370.radiantphysics.com/papers/) include a multi-source flight reconstruction. [The Search for MH370 archive](https://www.mh370search.com/archive/) includes alternative trajectory and timing analyses. They are useful for identifying assumptions to test. Trace each input back to its source, record missing data and treat disagreement as a research question. No independent group's proposed location is adopted here.

The [mh370-analysis-tool repository](https://github.com/mkmyhre/mh370-analysis-tool) documents a Rust-based analysis application with satellite and sonar visualizations. Its README identifies the code as MIT and distinguishes the underlying data sources. Before reusing a component, check the exact revision and licence notices and test units against an official example. No third-party code or compiled datasets were imported. The compact Python implementation can run offline and be audited independently.

## Priorities for the next studies

1. Have a separate contributor transcribe all calibration rows, reproduce the metrics and flag differences by row.
2. Bound the changes caused by rounding and compare against a second implementation using an independently documented interpolation method. Keep the existing benchmark frozen.
3. Prove a single survey tile has adequate licence, sensor metadata and quality masks. Quantify valid, obscured and unknown area with an uncertainty statement.
4. Pre-register a withheld drift or satellite test with independent observations. Disclose missing data and negative outcomes before proposing any wider interpretation.
