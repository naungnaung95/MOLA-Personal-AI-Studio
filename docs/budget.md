# Budget tracking

The app records manually timed GPU sessions in a local SQLite file. It does not query RunPod billing and cannot automatically stop the Pod.

Example planning assumptions (not guaranteed live prices):
- GPU: $0.27/hour
- GPU cap: 32 hours/month
- Network Volume: 40GB
- Storage assumption: $0.07/GB-month

Example arithmetic:
- GPU: 32 × $0.27 = $8.64
- Storage: 40 × $0.07 = $2.80
- Subtotal: $11.44 before container disk, taxes, transfer, idle charges or other resources.

Check current RunPod pricing in the console before deployment:
https://www.runpod.io/pricing

Operational checklist:
1. Start Pod in RunPod console.
2. Start the timer in the app.
3. Generate only what is needed.
4. Stop the Pod in RunPod console.
5. Stop and record the timer in the app.
6. Review RunPod invoice/usage separately and reconcile it with the local estimate.

Do not assume the app's estimate is the official bill.
