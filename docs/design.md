# Interface: <name>

> **Status:** Draft 
> **Owner:** <name> · **Updated:** <YYYY-MM-DD>
> **Spec:** <link to specs.md>


## Endpoints / operations

<!-- One per interface. Delete this block if the interface is UI-only. -->

```
<METHOD> <path> — <purpose>
Request:  <schema or fields>
Response: <schema or fields>
Errors:   <status codes and meanings>
```


## UI behavior
command-based navigation. Includes a cmd entry point in release
1. **`P-01 Authentication`**  
   --url ""
2. **`P-02 Course selection`**  
  Numbered selection  
  **Display:** 1. UGRD-CS6205 Automata Theory and Formal Language  
  **Input:** 1
3. **`P-03 Choose Quizzes`**  
  Numbered selection  || "all" parameter
  **Display:** 1. Prelim 2. Midterm 3. Prefinals
  **Input:** 1, 2 || all
4.  **`P-04 Parameters`**  
  --module "path\to\module"  (optional)
  --attempt 1 (throw error if exceeding max attempts)  
  --auto
6.  **`P-06 Overview`**  
  Displays information regarding the run


## Error cases (see architecture.md)

- Internet connection error - no connection/timeout  
- syntax error - invalid syntax  
- LLM error - cannot communicate with LLM, no LLM API connected

-  **P-01**  
 url error: Invalid link  
credential error: invalid credentials

-   **P-02**    
input error - invalid input

-  **P-03**    
 input error - invalid input

- **P-04**  
parameter error - invalid parameter

- **P-05**

- **P-06**  


## Notes

- 
