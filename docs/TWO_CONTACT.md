# Which current sensor resolves net transport?

A simulated single-electron dot has two charge states, empty and filled. An electron can enter or leave through either the source or the drain. The target is the number delivered to the drain minus the number entering from the drain. The dot starts empty. Each allowed channel has the same rate in this illustrative mechanism. The charge detector is ideal.

| What the researcher supplies | What the result answers | Editable request |
| --- | --- | --- |
| Directed channels and candidate sensors | Which one-event substitutions can a sensor distinguish? | `design --example two-contact` |
| Observed charge frames and a source count | Which transfers fit this trajectory? | `posterior --example two-contact-gross` or `two-contact-signed` |
| A rate model and three future measurements | How often would the next estimate be wrong? | `compare-protocols --example two-contact` |

```sh
homological-observability design --example two-contact
homological-observability posterior --example two-contact-gross
homological-observability posterior --example two-contact-signed
homological-observability compare-protocols --example two-contact
```

## Which histories fit one source click?

Both source sensors distinguish each local alternative. Over a whole excursion observed as empty → filled → empty, one source click can come from an electron that enters through the source and leaves through the drain, or from the reverse transfer. Under the symmetric rates the two signs are equiprobable. Recording the sign of the source current resolves this ambiguity.

## Choose a sensor for a new trial

Changing the target changes the best source sensor. With ideal charge frames
at 0.1 and 0.2 s and each rate equal to 1/s, the probability of a wrong
integer in a newly prepared trial is:

| Target at the drain | Charge frames | Add source clicks | Add signed source current |
| --- | ---: | ---: | ---: |
| Net transfer | 0.165835 | 0.015485 | **0** |
| Total activity in both directions | 0.172704 | **0.010820** | 0.016463 |

Each added sensor is compared with charge frames alone. Total activity counts crossings in both directions.

For total activity, give both drain directions increment `+1` and update `target.name` to `"total drain crossings in either direction"` so saved reports match the modified target. Keep the preparation,
rates and observation designs from the net-transfer case. The three risks for
each target can be checked by direct enumeration of marked Poisson paths.

## When charge frames can be wrong

With the initial island empty and the four rates equal to 1/s, compare the same two charge measurements at 0.1 and 0.2 s. Each frame independently misidentifies the charge with the stated probability. Both source counters record perfectly. Entries are the probability of a wrong net drain count on a new run.

| Frame error | Charge only | + clicks | + signed current |
| ---: | ---: | ---: | ---: |
| 0% | 16.58346% | 1.54853% | 0% |
| 1% | 16.58346% | 2.53305% | 1% |
| 5% | 16.58346% | 6.47111% | 4.99971% |
| 10% | 16.58346% | 11.22184% | 9.78128% |

Charge conservation equates signed drain output to signed source input minus the change in island occupancy. With known initial occupancy and an ideal final charge reading, the signed counter fixes the target. A mistaken final charge restores uncertainty. To substitute a measured symmetric frame error, edit `error` in this runnable comparison.

```python
from homological_observability import compare_recording_protocols
from homological_observability.record_io import recording_example

request = recording_example("compare-protocols", "two-contact")
error = 0.05
request["emissions"] = {
    "empty": {"0": 1 - error, "1": error},
    "filled": {"0": error, "1": 1 - error},
}
for scheme in compare_recording_protocols(request)["result"]["protocols"]:
    print(scheme["name"], f"{scheme['mixture_risk']:.5%}")
```

In the design request, `candidates` lists sensors. In a numerical request it lists physical models with rates. A protocol's `exact_readout` defines the sensor. A record's `exact_readout` gives its quantity **and the observed integer**. Use `--save-template FILE` to edit a request. Replacing a sensor changes what is observed. Replacing the loss changes the decision made from those observations.
