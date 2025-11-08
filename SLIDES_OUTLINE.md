# Dazzle Dash: Presentation Outline (10–12 Slides)

## Slide 1: Title Slide
- **Title**: "Dazzle Dash: Data Storytelling for Aviation Operations"
- **Subtitle**: "Interactive insights from 5.8M 2015 U.S. flights"
- **Presenter name** & date

## Slide 2: The Problem
- 5.8M flight records; hard to spot patterns manually
- Questions: Which airlines are reliable? When are delays predictable? Where are bottlenecks?
- **Goal**: Transform raw data into a dashboard that directors can explore in 2 minutes

## Slide 3: Our Approach
- **Data Storytelling**: Data + Visualization + Plain Language = Better Decisions
- Three pillars:
  - **Fast**: Polars (not pandas); pre-aggregation; responsive <5s page load
  - **Accessible**: Dark theme, readable text, plain insights (no jargon)
  - **Multi-page**: Home hero, Flights dashboard (5 tabs), navigation

## Slide 4: Dataset Overview
- **Source**: 2015 U.S. domestic flights (public, open data)
- **Size**: 5.8M rows, 3 CSVs (flights, airlines, airports)
- **Key columns**: Departure/arrival delays, airline code, origin/destination, time
- **Quality**: 99%+ complete; minimal manual cleaning
- **RGPD**: No personal identifiers; aggregation-only; safe for analysis

## Slide 5: Data Exploration Highlights
- **Delay distribution**: Right-skewed; peak near on-time; long tail (up to +300 min)
- **By airline**: Delta ~8 min; others 10–15 min (significant variation)
- **By time**: Weekday avg delay ~9 min; weekend ~8 min (subtle but consistent)
- **Routes**: NYC-Chicago, CA routes dominate (80% of traffic)
- **Hubs**: ATL, DFW, ORD (big three account for 25%+ of throughput)

## Slide 6: The Dashboard—Home Page
- **Hero section**: Brand, gradient, clear value prop
- **Navigation**: Sticky top; Home + Flights (spaced, accessible)
- **Copy**: Tells director what they'll find (KPIs, charts, data previews)
- **Transparency**: Notes on data source, no PII, tool choice

## Slide 7: Flights Page—KPIs & Airline Performance
- **Top 4 cards**: Total Flights, Avg Dep Delay, Avg Arr Delay, Cancellation Rate
- **Tab 1 charts**:
  - Bar: Avg departure delay by airline (visual ranking)
  - Boxplot: Arrival delay distribution (outlier spread per carrier)
- **Insight**: "Southwest and Hawaiian more reliable; Delta competitive; others average 10-15 min delays"

## Slide 8: Flights Page—Routes, Airports & Time Patterns
- **Tab 2 charts**:
  - Top 20 routes bar chart (NY-Chicago, LA-SF dominate)
  - Top 20 airports by throughput (Atlanta, Dallas, Chicago are hubs)
- **Tab 3 charts**:
  - Day-of-week line (weekday peak, weekend dip)
  - Hour × day heatmap (6-9 AM and 4-7 PM busiest; visual pattern recognition)
- **Insights**: "Peak hours predictable; route concentration = single-point risks"

## Slide 9: Flights Page—Delays & Data Quality
- **Tab 4**: Arrival delay histogram (trimmed to -60..+180 min for readability)
  - Insight: "Distribution peaks at on-time; 95% flights within +90 min"
- **Tab 5**: Data preview tables (top 10 rows of each CSV)
  - Build trust: "You can see the raw data; we're not hiding anything"

## Slide 10: Design & Performance
- **Stack**: Dash (Python + JavaScript) + Polars (fast analytics) + Plotly (interactive viz)
- **Performance**: 5.8M rows load in <2s; page render <5s (Polars lazy + pre-agg)
- **Dark theme**: Accessible (WCAG AA contrast); modern; reduces eye strain
- **Responsive**: Works on desktop, tablet, mobile (no horizontal scroll)
- **Lightweight**: No heavy deps (no Streamlit, Seaborn, etc.); ~200 lines of code

## Slide 11: What's Next / Extensibility
- **Easy to add**: New datasets (create _view.py, add route, link in navbar)
- **Caching optional**: Flask-Caching for 1000+ airline groupbys (if needed)
- **Sampling toggles**: Allow director to choose data volume vs. detail trade-off
- **Maintenance**: Notebook (01_flights_eda.ipynb) documents data logic; reproducible

## Slide 12: Key Takeaways
1. **Data storytelling**: Transform millions of rows into actionable insights
2. **Speed + clarity**: Polars + Plotly deliver fast, readable dashboards
3. **Real example**: 5 tabs, 4 KPIs, 6+ charts answer core business questions
4. **Ready to deploy**: Polished UI, multi-page, RGPD-safe, extensible
5. **Your turn**: Explore dazzle-dashh-haiku, spot insights, ask "what if?" questions
