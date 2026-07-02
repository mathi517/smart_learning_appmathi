import pandas as pd

def get_recommendations(user_style, courses_list):
    if not courses_list:
        return []
        
    df = pd.DataFrame(courses_list)
    recommended_df = df[df['style_type'].str.lower() == user_style.lower()]
    
    if recommended_df.empty:
        return courses_list
        
    return recommended_df.to_dict(orient='records')