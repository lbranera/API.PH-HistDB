import pandas as pd
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from methods import exponential_growth, linear_interpolation
from schemas import FilterQuery, SearchQuery

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

def read_csv(file_path):
    df = pd.read_csv(file_path).astype(object)
    if "value" in df.columns:
        df["value"] = pd.to_numeric(
            df["value"].astype("string").str.strip(),
            errors="coerce",
        )
    df = df.where(df.notna(), None)
    return df

def get_json(df):
    result = df.to_dict(orient='records')
    return result

def filter(query: FilterQuery):
    filtered_df = read_csv("./db/observations.csv")

    if not query.include_months:
        filtered_df = filtered_df[filtered_df["month"].isna()]

    variables_df = read_csv("./db/variables.csv")
    citations_df = read_csv("./db/citations.csv")

    # filter by theme id through the variables table
    if query.theme_id is not None:
        matching_variable_ids = variables_df.loc[
            variables_df["theme_id"] == query.theme_id, "id"
        ]
        filtered_df = filtered_df[filtered_df["variable_id"].isin(matching_variable_ids)]

    # filter by source id through the citations table
    if query.source_id is not None:
        matching_citation_ids = citations_df.loc[
            citations_df["source_id"] == query.source_id, "id"
        ]
        filtered_df = filtered_df[filtered_df["citation_id"].isin(matching_citation_ids)]

    # filter by variable id
    if query.variable_id is not None:
        filtered_df = filtered_df[filtered_df["variable_id"] == query.variable_id]

    # filter by geography id
    if query.geography_id is not None:
        filtered_df = filtered_df[filtered_df["geography_id"] == query.geography_id]

    # filter by geography level
    if query.geography_level is not None:
        geography_df = read_csv("./db/geography.csv")
        geography_levels = geography_df.set_index("id")["level"].to_dict()
        matching_indexes = []

        for index, observation in filtered_df.iterrows():
            geography_id = observation["geography_id"]
            if (
                geography_id in geography_levels
                and geography_levels[geography_id] == query.geography_level
            ):
                matching_indexes.append(index)

        filtered_df = filtered_df.loc[matching_indexes]

    # filter by start year
    if query.start_year is not None:
        filtered_df = filtered_df[filtered_df["year"] >= query.start_year]

    #filter by end year
    if query.end_year is not None:
        filtered_df = filtered_df[filtered_df["year"] <= query.end_year]

    # add variable and geography dict in filtered df
    geography_df = read_csv("./db/geography.csv")

    variables_dict = variables_df.set_index("id").to_dict("index")
    geography_dict = geography_df.set_index("id").to_dict("index")

    filtered_df["variable"] = filtered_df["variable_id"].map(
        lambda x: {"id": x, **variables_dict.get(x, {})}
    )

    filtered_df["geography"] = filtered_df["geography_id"].map(
        lambda x: {"id": x, **geography_dict.get(x, {})}
    )

    # add citations and sources dict in filtered df
    citations_df = read_csv("./db/citations.csv")
    citations_dict = citations_df.set_index("id").to_dict("index")    
    sources_df = read_csv("./db/sources.csv")
    sources_dict = sources_df.set_index("id").to_dict("index")

    for citation_id, citation in citations_dict.items():
        source_id = citation.pop("source_id", None)
        citation.pop("source_slug")

        citation["source"] = (
            {"id": source_id, **sources_dict.get(source_id, {})}
            if source_id is not None
            else None
        )

    filtered_df["citation"] = filtered_df["citation_id"].map(
        lambda x: {"id": x, **citations_dict.get(x, {})}
    )

    filtered_df = filtered_df.drop(columns=["variable_id", "geography_id", "citation_id"])
    filtered_df = filtered_df.sort_values(by=["year", "month"])
    return filtered_df

''' API Endpoints '''

@app.get("/")
def home():
    observations_df = read_csv("./db/observations.csv")
    sources_df = read_csv("./db/sources.csv")
    variables_df = read_csv("./db/variables.csv")

    return {
        "message": "Welcome to the API.PH-HistDB!",
        "version": 1.0,
        "author": "Lorenz Timothy Barco Ranera",
        "data_size": len(observations_df),
        "sources_size": len(sources_df),
        "variables_size": len(variables_df),
    }

@app.get("/themes", tags=["Themes"])
def get_themes():
    df = read_csv("./db/themes.csv")
    result = get_json(df)

    return {
        'size': len(result),
        'data': result
    }

@app.get("/variables", tags=["Variables"])
def get_variables():
    df = read_csv("./db/variables.csv")
    result = get_json(df)

    return {
        "size": len(result),
        "data": result
    }

@app.get("/variables/theme/{theme_id}", tags=["Variables"])
def get_variables_by_theme(theme_id: int):
    df = read_csv("./db/variables.csv")
    filtered_df = df[df["theme_id"] == theme_id]
    result = get_json(filtered_df)

    return {
        "size": len(result),
        "data": result,
    }

@app.get("/variables/{variable_id}", tags=["Variables"])
def get_variable(variable_id: int):
    df = read_csv("./db/variables.csv")
    filtered_df = df[df["id"] == variable_id]

    if filtered_df.empty:
        raise HTTPException(status_code=404, detail="Variable not found")

    result = get_json(filtered_df)
    return result[0]

@app.get("/sources", tags=["Sources"])
def get_sources():
    df = read_csv("./db/sources.csv")
    df = df.sort_values("title")
    result = get_json(df)
    return {
        "size": len(result),
        "data": result
    }

@app.get("/sources/{source_id}", tags=["Sources"])
def get_source(source_id: int):
    df = read_csv("./db/sources.csv")
    filtered_df = df[df["id"] == source_id]

    if filtered_df.empty:
        raise HTTPException(status_code=404, detail="Variable not found")

    result = get_json(filtered_df)
    return result[0]

@app.get("/sources/{source_id}/data", tags=["Sources"])
def get_source_data(source_id: int):
    filter_query = FilterQuery(
        source_id=source_id,
    )

    data = filter(filter_query)
    result = get_json(data)

    return {
        "size": len(result),
        "data": result
    }

@app.get("/geography/level/{level}", tags=["Geography"])
def geography_by_level(level: int):
    df = read_csv("./db/geography.csv")
    filtered_df = df[df["level"] == level]
    filtered_df = filtered_df.sort_values("name")
    result = get_json(filtered_df)

    return {
        "size": len(result),
        "data": result,
    }

@app.post("/search", tags=["Search"])
def search_data(query: SearchQuery):
    filtered_df = filter(query)
    result = get_json(filtered_df)

    return {
        "metadata": {
            "query": query,
            "size": len(result),
        },
        "data": result
    }

@app.get("/estimate-pop/{geography_id}/{year}", tags=["Estimate"])
def estimate_population(geography_id: int, year: int):
    filter_query = FilterQuery(
        variable_id=1,
        geography_id=geography_id,
        include_months=False,
    )

    population_df = filter(filter_query)
    population_df = population_df.dropna(subset=["year", "value"]).copy()

    if population_df.empty:
        raise HTTPException(
            status_code=404,
            detail="No population observations found for the geography",
        )

    population_df["year"] = pd.to_numeric(population_df["year"], errors="coerce")
    population_df["value"] = pd.to_numeric(population_df["value"], errors="coerce")
    population_df = population_df.dropna(subset=["year", "value"])
    population_df = population_df.drop_duplicates(subset=["year"])
    population_df = population_df.sort_values("year")

    actual_population = population_df.loc[
        population_df["year"] == year, "value"
    ]
    if not actual_population.empty:
        value = float(actual_population.iloc[0])
        return {
            "geography_id": geography_id,
            "year": year,
            "estimates": {
                "exponential_growth": int(value) if value.is_integer() else value,
                "linear_interpolation": None,
            },
        }

    try:
        predicted_exponential_population = exponential_growth(population_df, year)
    except ValueError as error:
        raise HTTPException(
            status_code=422,
            detail=str(error),
        )
    predicted_linear_interpolation_population = linear_interpolation(
        population_df,
        year,
    )

    return {
        "geography_id": geography_id,
        "year": year,
        "estimates": {
            "exponential_growth": predicted_exponential_population,
            "linear_interpolation": predicted_linear_interpolation_population,
        },
    }
