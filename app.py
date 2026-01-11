import streamlit as st
import pandas as pd
import io
import math
import re

# --- BUSINESS LOGIC & GRADING ---
def get_final_grade(score, severe_events_count, severe_types_found):
    grade_char = ""
    code = 0
    note = ""

    # Grade Thresholds based on instructions:
    # 0-4: A
    # 5-8: B
    # >8: C
    if score <= 4:
        grade_char = "א'"
        code = 3604
    elif 5 <= score <= 8:
        grade_char = "ב'"
        code = 3605
    else:
        grade_char = "ג'"
        code = 3606
        note = "נדרש הליך משמעתי (שיח, הורים, רכזת). "
    
    # Grade D Logic: Based on "Refusal of authority" or "Harming dignity"
    # We flag this if severe events exist.
    if severe_events_count > 0:
        severe_details = ", ".join(severe_types_found)
        note = f"⚠️ שים לב: נמצאו {severe_events_count} אירועים חמורים ({severe_details}). יש לשקול ציון ד' (3607) בגין אי קבלת סמכות או פגיעה בכבוד. " + note

    return grade_char, code, note

def parse_cell_value(value):
    """
    Parses a cell from Mashov. 
    Can be empty, a number (e.g., '3'), or a text list (e.g., 'event1, event2').
    """
    if pd.isna(value) or value == '': return 0
    if isinstance(value, (int, float)): return int(value)
    if isinstance(value, str):
        clean_val = value.strip()
        if not clean_val: return 0
        # If it looks like a number, return it
        if clean_val.replace('.', '', 1).isdigit(): return int(float(clean_val))
        # If it's text, count the items separated by delimiters
        separators = r'[;, \n]+'
        items = [i for i in re.split(separators, clean_val) if i]
        return len(items)
    return 0

def process_file(uploaded_file):
    # Determine file type
    if uploaded_file.name.endswith('.csv'):
        try:
            df = pd.read_csv(uploaded_file, header=2)
        except:
            df = pd.read_csv(uploaded_file, header=2, encoding='utf-8-sig')
    else:
        df = pd.read_excel(uploaded_file, header=2)

    # Clean column names (strip spaces)
    df.columns = [str(c).strip().replace('  ', ' ') for c in df.columns]

    # --- CATEGORY MAPPING BASED ON NEW INSTRUCTIONS ---
    
    # Weight x1 (Behavioral Discipline):
    # REMOVED: 'ציוד' (Equipment) - categorized as Student-ship (תלמידאות)
    cat_x1 = [
        'הפרעה', 
        'איחור', 
        'שימוש בטלפון נייד', 'נייד', 'טלפון', 
        'בעיית תלבושת', 'תלבושת', 
        'אלימות מילולית', 'צעקה', 
        'ונדליזם', 
        'הצקה'
    ]
    
    # Weight x2 (Severe / Double Weight):
    cat_x2 = [
        'שוטטות', 
        'סירוב להוראת מורה', 'סירוב', 
        'אלימות פיזית', 
        'עזיבת שטח', 'בריחה', 'עזיבת'
    ]
    
    # Positive Reinforcement (Offset):
    # Includes "Active Participation" per instructions
    cat_pos = ['חיזוק חיובי', 'השתתפות פעילה', 'מילה טובה']
    
    # Categories that specifically flag Grade D potential (Authority/Dignity issues)
    cat_severe_flag = ['סירוב', 'אלימות פיזית', 'אלימות מילולית', 'הצקה']

    # Identify columns in the uploaded file
    cols_x1 = [c for c in df.columns if any(k in c for k in cat_x1)]
    cols_x2 = [c for c in df.columns if any(k in c for k in cat_x2)]
    cols_pos = [c for c in df.columns if any(k in c for k in cat_pos)]
    
    # Helper to find specific severe columns for the note
    cols_severe_specific = [c for c in df.columns if any(k in c for k in cat_severe_flag)]

    results = []

    for index, row in df.iterrows():
        try:
            # Attempt to find Name and ID columns
            possible_name_cols = [c for c in df.columns if 'שם' in str(c) and 'תלמיד' in str(c)]
            possible_id_cols = [c for c in df.columns if 'ת.ז' in str(c)]
            
            if possible_name_cols:
                name = row[possible_name_cols[0]]
            else:
                name = row.iloc[2] # Fallback by position

            if possible_id_cols:
                student_id = row[possible_id_cols[0]]
            else:
                student_id = row.iloc[1] # Fallback
                
        except:
            continue

        if pd.isna(name): continue

        # --- CALCULATIONS ---
        
        # 1. Sum Regular Events (x1)
        sum_x1 = sum(parse_cell_value(row[c]) for c in cols_x1)
        
        # 2. Sum Severe Events (x2)
        count_x2 = sum(parse_cell_value(row[c]) for c in cols_x2)
        
        # 3. Sum Positive
        pos_count = sum(parse_cell_value(row[c]) for c in cols_pos)

        # 4. Identify specific severe types for the note
        severe_types_found = []
        for c in cols_severe_specific:
            if parse_cell_value(row[c]) > 0:
                severe_types_found.append(c)

        # 5. Math
        total_before = sum_x1 + (2 * count_x2)
        reductions = math.floor(pos_count / 4) # Every 4 positives cancel 1 negative score point
        
        final_score = max(0, total_before - reductions)
        
        # 6. Get Grade
        grade, code, note = get_final_grade(final_score, count_x2, severe_types_found)

        results.append({
            'שם התלמיד': name,
            'ת.ז.': str(int(student_id)) if pd.notnull(student_id) and student_id != 0 else '',
            'אירועים רגילים': sum_x1,
            'אירועים כפולים (x2)': count_x2,
            'חיזוקים': pos_count,
            'קיזוז (4:1)': reductions,
            'ניקוד סופי': final_score,
            'ציון תעודה': grade,
            'קוד משו"ב': code,
            'הערות': note
        })

    return pd.DataFrame(results)

# --- STREAMLIT UI ---
st.set_page_config(page_title="מחשבון התנהגות", layout="wide")
st.markdown("""
<style>
    .stApp { direction: rtl; text-align: right; }
    h1, h2, h3, p, div, label, .stMarkdown, .stButton { text-align: right !important; }
    .stDataFrame { direction: ltr; } 
    /* Force table text to right alignment in cells if needed */
    .dataframe { text-align: right !important; }
</style>
""", unsafe_allow_html=True)

st.title("📊 מחשבון אוטומטי - ציוני התנהגות")

st.info("""
**הנחיות לחישוב (לפי חוזר מנכ"ל/הנחיות ביה"ס):**
* **ציון א (3604):** 0-4 נקודות.
* **ציון ב (3605):** 5-8 נקודות.
* **ציון ג (3606):** מעל 8 נקודות (מחייב הליך משמעתי).
* **ציון ד (3607):** במקרים של אי קבלת סמכות או פגיעה בכבוד (מסומן בהערות).
* **תלמידאות:** ציוד ושיעורי בית **אינם** נכללים בחישוב זה.
* **קיזוז:** כל 4 חיזוקים/השתתפות פעילה מבטלים נקודת חובה אחת.
""")

uploaded_file = st.file_uploader("גרור לכאן קובץ אקסל (מונה כללי)", type=['xlsx', 'csv'])

if uploaded_file:
    with st.spinner('מעבד נתונים...'):
        try:
            df_result = process_file(uploaded_file)
            st.success(f"עובדו בהצלחה {len(df_result)} תלמידים")
            
            # Display interactive table
            st.dataframe(df_result, use_container_width=True)
            
            # Export logic
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
                df_result.to_excel(writer, index=False, sheet_name='ציונים')
                worksheet = writer.sheets['ציונים']
                worksheet.set_column('A:J', 15)
                worksheet.right_to_left() 
            
            st.download_button(
                label="📥 הורד קובץ אקסל מוכן", 
                data=buffer.getvalue(), 
                file_name="ציוני_התנהגות_מעובד.xlsx", 
                mime="application/vnd.ms-excel"
            )
        except Exception as e:
            st.error(f"שגיאה בעיבוד הקובץ: {e}")
