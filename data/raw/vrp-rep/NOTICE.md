# Notice - data retrieved from VRP-REP

These files were retrieved from https://www.vrp-rep.org/ by `scripts/vrprep_harvest.py`.

* VRP-REP describes itself as an open-data platform. Per its FAQ (https://www.vrp-rep.org/faq.html), public datasets can be viewed
  and downloaded by any visitor; private datasets are never fetched here.
* The FAQ does not state a licence for individual datasets. Datasets without an explicit licence are flagged in
  `data/vrprep/LICENCE_REVIEW.csv`; check the dataset's VRP-REP page before redistributing or using them commercially.
* **Please give credit.** Cite the platform, the dataset (`VRP-REP:<id>`, owner and alias) and the publication(s) the dataset was
  proposed in. `data/vrprep/CITATIONS.md` lists all of them; each dataset folder has a `SOURCE.json` with URL, archive SHA-256,
  owner, references and any files skipped for size. `evrp vrprep cite <vrprep-id>` prints BibTeX.
* Platform citation: J.E. Mendoza, C. Gueret, M. Hoskins, H. Lobit, V. Pillac, T. Vidal, D. Vigo. VRP-REP: the vehicle routing
  community repository. Third meeting of the EURO Working Group on Vehicle Routing and Logistics Optimization (VeRoLog), Oslo, 2014.
