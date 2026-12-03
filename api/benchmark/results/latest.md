# Extraction benchmark (20 synthetic resumes, gemini-2.5-flash)

- PDF text coverage (pypdf): **100.0%** of ground-truth strings found
- Failed extractions: **0**
- Latency per resume: median **4.4 s**, max 11.2 s
- Name / email / phone accuracy: 100.0% / 100.0% / 100.0%
- Resumes with every project found and none invented: **100.0%**
- Items filed in the wrong section (club role as job, or job as club role): **0**

| Field | Precision | Recall | F1 |
|---|---|---|---|
| Skills | 100.0% | 100.0% | 100.0% |
| Education entries | 100.0% | 100.0% | 100.0% |
| Projects | 100.0% | 100.0% | 100.0% |
| Project technologies | 100.0% | 100.0% | 100.0% |
| Experience | 100.0% | 100.0% | 100.0% |
| Positions of responsibility | 100.0% | 100.0% | 100.0% |

| Layout | Resumes | Project F1 | Skills F1 | Experience F1 |
|---|---|---|---|---|
| classic | 5 | 100.0% | 100.0% | 100.0% |
| compact | 5 | 100.0% | 100.0% | 100.0% |
| table | 5 | 100.0% | 100.0% | 100.0% |
| two_column | 5 | 100.0% | 100.0% | 100.0% |
