# 📘 DESIGN.md  

---

# OpenAlex Pipeline — Design Document

## 1. Purpose  
This pipeline retrieves publication counts and recent publications for educational institutions using the OpenAlex API. It is designed to support:

- **Philanthropic decision systems**  
- **Automated institutional evaluation**  
- **Long‑term reproducibility**  
- **Regression‑tested correctness**  

The design emphasizes:

- Robustness  
- Transparency  
- Maintainability  
- Extensibility  

---

## 2. High‑Level Architecture

The system consists of three major layers:

### **A. Core Pipeline (`get_counts.py`)**
Responsible for:

- Reading input CSV  
- Normalizing headers  
- Resolving institution names  
- Querying OpenAlex  
- Producing Level 1 and Level 2 outputs  

### **B. Reliability Layer**
Includes:

- Automatic retry  
- Polite rate limiting  
- Parallel requests  
- Caching  
- Fallback institution name inference  

These features ensure the pipeline behaves well with a live API and remains fast and stable.

### **C. Regression Testing Layer**
Includes:

- `regression_test.py`  
- `refresh_golden.py`  
- Golden files  

This layer ensures the pipeline remains correct as:

- Code evolves  
- OpenAlex data changes  
- Institution matching logic improves  

---

## 3. Data Flow

### **Input**
A CSV with fields:

- `org_name`  
- `category`  
- `composite_score`  
- `ein`  
- `StateAbbreviation`  
- `WebsiteAddress`  

### **Processing Steps**

1. **Header normalization**  
   Removes BOM, trims whitespace.

2. **Institution resolution**  
   - First try fuzzy search on `org_name`  
   - If no match, infer name from `WebsiteAddress`  
   - Cache results  

3. **Level 1 (summary)**  
   - Fetch publication count  
   - Parallelized  
   - Cached  
   - Output: `publication_counts.csv`

4. **Level 2 (detailed)**  
   - Fetch recent N publications  
   - Extract title, year, source, DOI  
   - Output: `detailed_publications.md`

5. **Error handling**  
   - Retry on 429  
   - Exponential backoff  
   - Graceful fallback  

---

## 4. Institution Name Resolution

### **Primary method**
OpenAlex fuzzy search:

```
search = org_name
```

### **Fallback method**
If no match:

1. Parse domain from `WebsiteAddress`  
2. Strip prefixes (`www.`, `home.`, etc.)  
3. Extract base name (`dartmouth.edu` → “dartmouth”)  
4. Retry fuzzy search  

This resolves cases like:

- “TRUSTEES OF DARTMOUTH COLLEGE”  
- “PRESIDENT AND FELLOWS OF HARVARD COLLEGE”  

---

## 5. OpenAlex Query Strategy

### **Publication Count**
```
GET /works?filter=institutions.id:I123&per-page=1
```

### **Recent Publications**
```
GET /works?filter=institutions.id:I123&sort=publication_date:desc&per-page=N
```

### **Rate Limiting**
- 0.2s delay between cursor pages  
- Retry on 429  
- Respect `Retry-After` header  

### **Parallelism**
- ThreadPoolExecutor  
- Max workers configurable  

---

## 6. Regression Testing Strategy

### **Level 1**
Golden file contains exact publication counts for:

- MIT  
- Babson  
- Wellesley  

These counts drift over time, so golden files must be refreshed.

### **Level 2**
Golden file contains **structure only**, not content:

- Institution header  
- Publication count header  
- Input attributes header  
- Recent publications header  

This ensures stability even as OpenAlex metadata changes.

### **Golden File Refresh**
`refresh_golden.py` regenerates:

- Level 1 golden CSV  
- Level 2 structure golden file  

This keeps the regression suite aligned with current behavior.

---

## 7. Extensibility

The system is designed to support:

- Additional levels (e.g., Level 3: author networks)  
- Additional data sources (e.g., Crossref, NIH Reporter)  
- Integration with your philanthropic agent ecosystem  
- Automated nightly runs  
- Database persistence  

---

## 8. Design Principles

### **A. Deterministic behavior**
Given the same input and same OpenAlex state, output is reproducible.

### **B. Fail‑safe defaults**
If an institution cannot be resolved:

- Level 1 → count = 0  
- Level 2 → “No matching institution found”  

### **C. Human‑readable outputs**
CSV and Markdown are chosen for transparency and longevity.

### **D. Minimal external dependencies**
Only Python standard library + `requests`.

### **E. Long‑term maintainability**
Clear separation of:

- Core logic  
- Reliability logic  
- Testing logic  

---

# 📊 Pipeline Diagram

Below is a conceptual diagram you can include in DESIGN.md or keep separately.

```
                   +---------------------------+
                   |       input_csv.csv       |
                   +-------------+-------------+
                                 |
                                 v
                     +---------------------+
                     |  Header Normalizer  |
                     +---------------------+
                                 |
                                 v
                     +---------------------+
                     | Institution Resolver|
                     |  - fuzzy search     |
                     |  - website fallback |
                     |  - caching          |
                     +---------------------+
                                 |
                +----------------+----------------+
                |                                 |
                v                                 v
     +---------------------+           +------------------------+
     |   Level 1 Engine    |           |    Level 2 Engine      |
     |  (publication count)|           | (recent publications)  |
     +---------------------+           +------------------------+
                |                                 |
                v                                 v
+-----------------------------+      +------------------------------+
| publication_counts.csv      |      | detailed_publications.md     |
+-----------------------------+      +------------------------------+

                +-----------------------------------------------+
                |           Regression Test Layer                |
                | regression_test.py                             |
                | refresh_golden.py                              |
                | golden files                                   |
                +-----------------------------------------------+
```

