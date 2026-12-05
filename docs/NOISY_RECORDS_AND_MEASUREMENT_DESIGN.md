# Count inference and measurement design with noisy records

An electron enters an empty island from the source or the drain. The island now holds one electron. Even a perfect charge reading leaves open which contact carried the current. How much can a sequence of charge readings tell us about the **net number of electrons delivered to the drain**? What would we gain by also measuring the source current?

The paper [1] studies which integer histories can be recovered from noiseless vertex snapshots and optional exact counters as the sampling interval changes. For a finite run with a calibrated detector, the physical count and the instrument record have a joint probability law. Conditioning on the readings gives the count probabilities for this run. Averaging the minimum conditional loss over possible readings gives the risk of using that instrument on the next run.

## The joint law of a count and a record

Prepare a finite-state system with initial distribution $\mu$. Each candidate model $m$ assigns a rate $q_e$ to every channel $e:i\to j$. Each firing adds an integer mark to the target count $Z$. For net drain transfer the marks are $+1$ for an electron leaving through the drain, $-1$ for one entering there, and zero at the source. A target with an additional endpoint term $V(X_T)-V(X_0)$ adds $V(j)-V(i)$ to the channel mark at each firing. These terms telescope. Denote the resulting increment by $g_e$.

Track the state and the count together. Their generator acts on a function $f$ by

$$
(\mathcal G_m f)(i,z)
=\sum_{e:i\to j} q_e [f(j,z+g_e)-f(i,z)],
$$

where the sum includes all channels leaving $i$ in model $m$. Two channels with the same endpoints can send mass to different counts. A channel that returns to its starting state can do so as well.

A protocol $S$ reads the detector at prescribed times $0\le t_1<\cdots<t_K=T$. Let $b(y\mid j)$ be the calibrated probability of recording symbol $y$ in state $j$. Frame draws are independent given the hidden trajectory. If the detector has a finite response time, the hidden state $j$ can include both the physical state and the detector state. Write $P_{m,k}$ for the transition kernel of the state and count from $t_{k-1}$ to $t_k$, with $t_0=0$. At constant rates it is $\exp[(t_k-t_{k-1})\mathcal G_m]$. For prescribed rate changes, compose the kernels of the successive constant-rate intervals in time order.

Initially $u_0(i,z)=\mu(i)\mathbf{1}_{\{z=0\}}$. Propagation to the next frame followed by multiplication by the likelihood of its reading gives

$$
u_k(j,z)=b(y_k\mid j)\sum_{i,n} u_{k-1}(i,n)P_{m,k}((i,n),(j,z)).
$$

Thus $u_k(j,z)$ is the joint mass of the first $k$ readings, state $j$ and count $z$. If the protocol also measures an exact cumulative counter, propagate its increments in a second count coordinate and select the observed value at $T$. For an observed click count with imperfect detection, split each event rate into detected and missed contributions according to its efficiency. The likelihood of the observed total sums over detected counts, adding independent Poisson dark counts. Summing the resulting joint mass over the final state gives $J_{m,S}(z,y)=\Pr_m(Z=z,Y=y\mid S)$, where $y$ includes every observed reading. This is the forward recursion for a hidden Markov model [2] applied to a marked jump process. [Instrument models and runnable requests](FINITE_RECORDS.md#observe-a-detector-and-infer-a-physical-channel-count)

## What happened on this run?

Let $w_m$ be the model probabilities before seeing this record. Write $J_S(z,y)=\sum_m w_m J_{m,S}(z,y)$ and $p_S(y)=\sum_z J_S(z,y)$. For a record with $p_S(y)>0$,

$$
\Pr(Z=z\mid y,S)=\frac{J_S(z,y)}{p_S(y)}.
$$

Under unit loss for a wrong integer, any count with the largest posterior probability is an optimal estimate. Its conditional probability of error is one minus that largest probability. The same normalization updates the model weights to $w_m\sum_zJ_{m,S}(z,y)/p_S(y)$. These updated weights can serve as priors for a fresh run when the two runs are independent given the same model. The likelihood of the first record enters once. [Using one acquisition to plan the next](FINITE_RECORDS.md#carrying-current-weights-to-an-independent-acquisition)

On the two-contact island, let $C$ count electrons entering through the source minus those leaving through it. For island occupancy $X\in\{0,1\}$, conservation of charge gives

$$
Z=C-(X_T-X_0).
$$

Suppose all four channel rates are one per second. The island starts empty, is observed filled at $0.1$ s, and empty at $0.2$ s, with ideal charge readings. An unsigned source counter registers one click. Even with arbitrarily many intervening jumps, every compatible path has as many entries as exits. At fixed jump times the contact choices are independent and equally likely. Given just one source click, each jump is equally likely to have produced it. Entries and exits therefore have equal weight, giving $\Pr(Z=1\mid y)=\Pr(Z=-1\mid y)=1/2$. If a signed source counter instead reads $C=+1$, the same charge readings fix $Z=+1$.

Now allow a 5% independent error in each charge reading. Keep the same readings and the exact signed source count $C=+1$. A final empty island gives $Z=1$, and a filled island gives $Z=0$. The forward recursion assigns these possibilities 65.37% and 34.63%, respectively. Reporting one electron therefore has a 34.63% chance of error on this particular record. To reproduce these probabilities, export the signed-counter request.

```sh
homological-observability posterior --example two-contact-signed --save-template signed.json
```

In `signed.json`, replace `emissions` with the [5% emission table](TWO_CONTACT.md#when-charge-frames-can-be-wrong), then run `homological-observability posterior signed.json`.

## Which measurement should we make next?

Let $L(a,z)$ be the loss for reporting $a$ when the true count is $z$. For each possible record, choose the action that minimizes its conditional expected loss. Averaging over records gives the Bayes risk of the protocol [3],

$$
\begin{aligned}
R(S)&=\sum_{y:p_S(y)>0}p_S(y)\min_a\mathbb E[L(a,Z)\mid y,S] \\
    &=\sum_y\min_a\sum_z J_S(z,y)L(a,z).
\end{aligned}
$$

Under unit loss for a wrong integer this becomes $1-\sum_y\max_z J_S(z,y)$. If the researcher also knows which model governs the run, the risk becomes $\sum_m w_m\sum_y\min_a\sum_z J_{m,S}(z,y)L(a,z)$. This is at most $R(S)$ because knowing the model still permits any decision based on the record alone.

For a newly prepared empty island, keep the rates and frame times above. Let each frame independently report the wrong charge with probability $\eta$, and assume each proposed source counter is exact. Each entry is the probability of reporting the wrong net drain count in this model.

| Frame error $\eta$ | Charge frames | Add source clicks | Add signed source current |
| ---: | ---: | ---: | ---: |
| 0% | 16.58346% | 1.54853% | 0% |
| 5% | 16.58346% | 6.47111% | 4.99971% |

With ideal charge readings the final occupancy and signed source count determine every trial's answer. With 5% frame error, the optimal estimate from the signed counter and the two charge readings is wrong on about 5% of all trials, even though the particular readings above carry a 34.63% conditional risk. For charge frames alone, zero is an optimal estimate for every pair of readings at both error rates, which accounts for the identical entries in the first column.

The rates give a direct check on the table. The total jump rate is two per second in either charge state, so each 0.1 s interval contains an independent Poisson number of jumps of mean 0.2. Assigning each jump to a contact with probability $1/2$ and applying the two frame-error probabilities gives the joint masses in the risk formula. [Reproduce the comparison](TWO_CONTACT.md#when-charge-frames-can-be-wrong)

## Which parallel channels can an exact counter distinguish?

Suppose two positive-rate channels have the same source and destination, their source is reachable from the preparation, and they give the same increments in every measured counter. Substituting one for the other preserves the state trajectory and the exact counter readings. If their target marks differ, it changes the answer.

Start in $i$ and hold the rates constant for time $T$. The density for exactly one jump, through channel $e:i\to j$ with $j\ne i$ at time $t$, is $e^{-a_i t}q_e e^{-a_j(T-t)}$, where $a_i$ and $a_j$ are the total event rates. The holding factors are common to all parallel channels. Conditional on one jump from a specified group, its channel probabilities are therefore proportional to their rates. The path density follows from Eq. (B.2) of [1]. For a vertex transition, Eqs. (F.34)–(F.35) give the same rate ratio in the short-interval limit.

For each conflicting pair, list the candidate counters whose increments differ. For a self-event include waiting as an alternative with zero increment. A set of counters resolves all these conflicts exactly when it includes a counter from each list. Searching by increasing set size therefore gives the minimum within the supplied pool whenever a solution exists. On the island, an unsigned source counter distinguishes the two ways to enter and the two ways to leave. One click over a complete excursion can still represent either sign of net transfer. [Channel witnesses](TARGET_TASKS.md#distinguish-parallel-physical-events)

## How much entropy can a truncated winding count hide?

The critical experiment also reports the entropy of the target after a specified readout. An integer winding can range over infinitely many values, so a small probability spread over many omitted windings can carry appreciable entropy. Fix the visible opportunity counts and the readout. Let $P$ and $Q$ be the conditional laws of the target on retained and omitted paths, respectively. Write $\rho$ for the omitted fraction of the readout's probability. The full conditional law is $M=(1-\rho)P+\rho Q$.

If $\rho=0$, the retained law is exact. For $0<\rho<1$, conditioning on the binary indicator of omission gives the weighted average of $H(P)$ and $H(Q)$. Forgetting the indicator increases entropy by at most its binary entropy $h_2(\rho)$. Hence, in nats,

$$
-\rho H(P) \le H(M)-H(P) \le h_2(\rho)+\rho H(Q).
$$

For a target in $\mathbb Z^d\times F$ with $F$ finite, a reference law proportional to $e^{-s\lVert x_{\mathrm{free}}\rVert_1}$, $s>0$, bounds the tail entropy. Here $x_{\mathrm{free}}$ is the vector of its $d$ winding coordinates. Nonnegativity of relative entropy gives

$$
H(Q)\le s \mathbb E_Q\lVert x_{\mathrm{free}}\rVert_1+\log Z_s,
\qquad Z_s=|F|\left(\frac{1+e^{-s}}{1-e^{-s}}\right)^d.
$$

Let $t>0$ be the retained probability mass for this readout. If the total omitted probability is at most $\epsilon$, the omitted fraction within the readout satisfies $\rho\le\delta=\epsilon/(t+\epsilon)$. A rare readout can therefore give a small omitted mass substantial conditional weight.

Let $B$ bound the unnormalized first moment of the free winding coordinates over all omitted paths, at the fixed opportunity counts. Restricting those paths to this readout and dividing by its probability gives $\rho\mathbb E_Q\lVert x_{\mathrm{free}}\rVert_1\le B/t$. The compound Poisson calculation obtains $B$ from the tail probability, the tail first moment of the number of events, the maximum winding increment per event and the fixed contributions from the observed opportunities and endpoint shift.

If $P$ has $D$ support points, then $H(P)\le\log D$. Binary entropy peaks at $1/2$, so its maximum for $0\le\rho\le\delta$ is $h_2(\min\{\delta,1/2\})$. Combining the two sides of the entropy inequality gives the conservative bound used in the calculation,

$$
\begin{aligned}
|H(M)-H(P)| &\le h_2(\min\{\delta,1/2\})+\delta\log D \\
            &\quad +sB/t+\delta\log Z_s.
\end{aligned}
$$

This bounds the effect of truncating the path sum. Floating-point evaluation introduces a separate numerical error. [Critical experiment](CRITICAL_EXPERIMENT.md) · [Numerical methods](NUMERICS.md#conditional-recovery-on-an-abelian-group)

## References

1. H. Liu, Y. Tian, Z. Wu and J. Cheng. **Stochastic Histories at Finite Temporal Resolution: Homological Observability and Information Phase Diagrams in Markov Jump Processes.** Zenodo, preprint v1 (2026). [doi:10.5281/zenodo.23424849](https://doi.org/10.5281/zenodo.23424849).
2. L. R. Rabiner. **A tutorial on hidden Markov models and selected applications in speech recognition.** *Proceedings of the IEEE* **77**, 257–286 (1989). [doi:10.1109/5.18626](https://doi.org/10.1109/5.18626).
3. J. O. Berger. **Statistical Decision Theory and Bayesian Analysis.** 2nd ed., Springer Series in Statistics, Springer New York (1985). [doi:10.1007/978-1-4757-4286-2](https://doi.org/10.1007/978-1-4757-4286-2).
