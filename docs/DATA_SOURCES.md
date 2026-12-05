# Data and mechanisms used in the examples

| Model example | Origin and use |
| --- | --- |
| [Parallel-channel motor](TARGET_TASKS.md#distinguish-parallel-physical-events) | An authored two-state mechanism and counters for testing which single steps can be distinguished. |
| [Winding and parity](CRITICAL_EXPERIMENT.md) | An authored 35-state graph for computing recovery of free and torsion coordinates at a critical sampling scale. |
| [Flashing ratchet](SCIENTIFIC_ML.md#model-and-data-provenance) | Flashing-ratchet model [1] with the rates used in NeuralMJP [2]. The package simulates paired trajectories to compare counters and evaluate predictions. |
| [Kinesin ATP count](FINITE_RECORDS.md#a-mechanical-and-chemical-target) | Six-state mechanism from Liepelt and Lipowsky [3]. A constructed record illustrates an exact chemical count. The K28C measurements below give mechanical displacements. |

## Air-table chiral spinners: measured angular trajectories

Li et al. describe the air-table experiment [4]. Shengkai Li deposited the tracked trajectories [5] under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The scoring example reads four original MATLAB files. It estimates color-specific clockwise and counterclockwise rates from recording 0185 and evaluates recordings 0186, 0194 and 0195. It maps angles to four sectors, withholds interior frames and scores the signed number of cut crossings against the dense 30 Hz reference. The primary comparison gives equal weight to each evaluation recording. The fitted model's integer decoding error fell from 37.02% to 11.18% when the midpoint was observed. A frequency decoder trained on the same visible sectors gave 32.75% and 8.08%. The three previously examined recordings provide a regression benchmark.

## Noisy electronic double dot: simulated instrument output

The ten physical transition rates come from Fig. 2(a) of Singh et al. [6]. The package generated its own 51 frames at 0.4 ms intervals. The preparation, three detector-response rates and independent 2% error per bit are illustrative. The prospective comparison uses a newly prepared 20 ms trajectory. Finite-response detector states draw on the approach of Naaman and Aumentado [7]. Singh et al. [8] describe a related experiment, including how low-pass filtering shifts detected jump times and how they handled timing jitter.

## Two-contact island: illustrative mechanism

A simulated island has four source and drain channels with equal rates of 1 s⁻¹. Its charge frames, count constraints and prospective measurement schedules are authored examples. The 16.58%, 1.55% and 0% values are model-conditional risks for net transfer on a newly prepared trial. [Two-contact example](TWO_CONTACT.md)

## K28C kinesin measured with MINFLUX

Wirth et al. measured kinesin dynamics with MINFLUX [9]. Jan Otto Wirth deposited the K28C measurements and MATLAB analysis [10] under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The 50 µM ATP, 8 nM motor file contains 125 traces. Homological Observability packages the first trace in `minflux_k28c.npz`. Its `raw` array preserves all 1,202 rows and 19 columns of that trace.

The source ZIP contains `Uncovering kinesin dynamics in neurites with MINFLUX - Repository/Data Repository/K28C/50µM/all_traces_K28C(g88)_50uM ATP 8nM motor.txt`. The deposited functions `load_raw_MF_data_to_LBV.m`, `calculateSCE.m`, `process_MF_data.m` and `automated_step_detection.m` document the trace layout and analysis. The Python example aligns each position with the next row’s photons and scan range, retains 331 localizations, and defines the positive axis from the net observed motion. It reports endpoint and fitted plateau displacement. ATP turnover and microtubule polarity would require independent measurements or calibration.

## F₁-ATPase model with hypothetical observations

Chen and Grubmüller developed the rotary mechanism [11]. Yixin Chen archived the parameter files and code in MarkovianF1 v1.0 [12]. The Git tag resolves to `858ac1190ee3502e5336e6858520b81e7a2ab503`. The file `MarkovModelPrediction/PerformPredictions/example/trained_parameters.sample.csv` supplies the first FINAL row, identified by `SET=(19-1)` and `POINT=FINAL`. [Parameter file at the fixed revision](https://github.com/YixinChen95/MarkovianF1/blob/858ac1190ee3502e5336e6858520b81e7a2ab503/MarkovModelPrediction/PerformPredictions/example/trained_parameters.sample.csv) · [MIT License](https://github.com/YixinChen95/MarkovianF1/blob/858ac1190ee3502e5336e6858520b81e7a2ab503/LICENSE)

Homological Observability uses 1 µM ATP and 1 nM ADP. Its `f1_channels.json` exports 8,856 directed marked events on the 972-state threefold-symmetry quotient of the 2,916-state mechanism. The example preserves each channel’s clock increment and uses the negative occupancy as the endpoint potential to recover net hydrolysis minus synthesis. The uniform preparation and the three orbit-constant observation masks at 0.25, 0.60 and 1.00 ms were specified for this calculation. They describe a hypothetical recording.

## References

1. É. Roldán and J. M. R. Parrondo. **Estimating Dissipation from Single Stationary Trajectories.** *Physical Review Letters* **105**, 150607 (2010). [doi:10.1103/PhysRevLett.105.150607](https://doi.org/10.1103/PhysRevLett.105.150607).
2. P. Seifner and R. J. Sánchez. **Neural Markov Jump Processes.** *Proceedings of the 40th International Conference on Machine Learning*, PMLR **202**, 30523–30552 (2023), Appendix J. [Paper and PDF](https://proceedings.mlr.press/v202/seifner23a.html).
3. S. Liepelt and R. Lipowsky. **Kinesin’s Network of Chemomechanical Motor Cycles.** *Physical Review Letters* **98**, 258102 (2007). [doi:10.1103/PhysRevLett.98.258102](https://doi.org/10.1103/PhysRevLett.98.258102).
4. S. Li et al. **Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners.** *Communications Physics* **7**, 136 (2024). [doi:10.1038/s42005-024-01619-4](https://doi.org/10.1038/s42005-024-01619-4).
5. Shengkai Li. **Data for “Memory of elastic collisions drives high minority spin and oscillatory entropy in underdamped chiral spinners”.** Trajectory dataset, Zenodo, v1 (2024). [doi:10.5281/zenodo.10899899](https://doi.org/10.5281/zenodo.10899899).
6. S. Singh et al. **Universal First-Passage-Time Distribution of Non-Gaussian Currents.** *Physical Review Letters* **122**, 230602 (2019). [doi:10.1103/PhysRevLett.122.230602](https://doi.org/10.1103/PhysRevLett.122.230602).
7. O. Naaman and J. Aumentado. **Poisson Transition Rates from Time-Domain Measurements with a Finite Bandwidth.** *Physical Review Letters* **96**, 100201 (2006). [doi:10.1103/PhysRevLett.96.100201](https://doi.org/10.1103/PhysRevLett.96.100201).
8. S. Singh et al. **Extreme reductions of entropy in an electronic double dot.** *Physical Review B* **99**, 115422 (2019). [doi:10.1103/PhysRevB.99.115422](https://doi.org/10.1103/PhysRevB.99.115422).
9. J. O. Wirth et al. **Uncovering kinesin dynamics in neurites with MINFLUX.** *Communications Biology* **7**, 661 (2024). [doi:10.1038/s42003-024-06358-4](https://doi.org/10.1038/s42003-024-06358-4).
10. Jan Otto Wirth. **Uncovering kinesin dynamics in neurites with MINFLUX – Repository.** Dataset and analysis code, Zenodo, v1 (2024). [doi:10.5281/zenodo.10718784](https://doi.org/10.5281/zenodo.10718784).
11. Y. Chen and H. Grubmüller. **A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase.** *Nature Communications* **17**, 5310 (2026). [doi:10.1038/s41467-026-73844-0](https://doi.org/10.1038/s41467-026-73844-0).
12. Yixin Chen. **MarkovianF1: Custom codes for “A minimal chemo-mechanical Markov model for rotary catalysis of F₁-ATPase”.** Software, Zenodo, v1.0 (2026). [doi:10.5281/zenodo.19133448](https://doi.org/10.5281/zenodo.19133448).
