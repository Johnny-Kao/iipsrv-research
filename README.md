# Eigen PCA research

Pinned upstream: `cee78dd034d6ffbd5e2e49a311b223c2a52997cf`. The supplied patch applies to the unchanged Transforms.cc blob from the earlier base. Verify the resulting source hash before building. Research only; no upstream submission.

The workflow checks full numerical and ownership contracts, allocation recovery, eigensolver numerical control, compatibility, actual server output and sanitizer. A separate hosted runner collects a narrow paired ABBA decision batch with raw timings, CPU, RSS, hashes and negative controls; no dedicated hardware or general performance claim. Prior supplied measurements are historical and not current CI evidence.
