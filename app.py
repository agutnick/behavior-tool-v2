import streamlit as st
import pandas as pd
import io
import math
import re

# --- Logic Functions ---

def get_final_grade(score, severe_events_count):
    grade_char = ""
    code = 0
    note = ""

    if score <= 4:
        grade_char = "א'"
        code = 3604
    elif 5 <= score <= 8:
        grade_char = "ב'"
        code = 3605
    else:
        grade_char = "ג'"
        code = 3606
        note = "נדרש הליך משמעתי"
    
    if severe_events_count > 0:
        note = f"שים לב: {severe_events_count} אירועים חמורים - לשקול ציון ד' (3607). " + note

    return grade_char, code, note

def parse_cell_value(value):
    if pd.isna(value) or value == '': return 0
    if isinstance(value, (int, float)): return int(value)
    if isinstance(value, str):
        clean_val = value.strip()
        if not clean_val: return 0
        if clean_val.replace('.', '', 1).isdigit(): return int(float(clean_val))
        separators = r'[;, \n]+'
        items = [i for i in re.split(separators, clean_val) if i]
        return len(items)
    return 0

def process_file(uploaded_file):
    # Determine file type and read accordingly
    if uploaded_file.name.endswith('.csv'):
        try:
            df = pd.read_csv(uploaded_file, header=2)
        except:
             df = pd.read_csv(uploaded_file, header=2, encoding='utf-8-sig')
    else:
        df = pd.read_excel(uploaded_file, header=2)

    # Clean header names
    df.columns = [str(c).strip().replace('  ', ' ') for c in df.columns]

    # --- Categories ---
    cat_x1 = ['הפרעה', 'איחור', 'שימוש בטלפון נייד', 'נייד', 'טלפון', 'בעיית תלבושת', 'תלבושת', 'אלימות מילולית', 'צעקה', 'ונדליזם', 'הצקה', 'ציוד']
    cat_x2 = ['שוטטות', 'סירוב להוראת מורה', 'סירוב', 'אלימות פיזית', 'עזיבת שטח', 'בריחה', 'עזיבת']
    cat_pos = ['חיזוק חיובי', 'השתתפות פעילה', 'מילה טובה']
    cat_severe_flag = ['סירוב', 'אלימות פיזית']

    # Map columns
    cols_x1 = [c for c in df.columns if any(k in c for k in cat_x1)]
    cols_x2 = [c for c in df.columns if any(k in c for k in cat_x2)]
    cols_pos = [c for c in df.columns if any(k in c for k in cat_pos)]
    cols_severe = [c for c in df.columns if any(k in c for k in cat_severe_flag)]

    results = []

    for index, row in df.iterrows():
        try:
            # Try to find Name/ID columns dynamically or use fixed positions
            possible_name_cols = [c for c in df.columns if 'שם' in str(c) and 'תלמיד' in str(c)]
            possible_id_cols = [c for c in df.columns if 'ת.ז' in str(c)]
            
            if possible_name_cols:
                name = row[possible_name_cols[0]]
            else:
                name = row.iloc[2] # Fallback to column C

            if possible_id_cols:
                student_id = row[possible_id_cols[0]]
            else:
                student_id = row.iloc[1] # Fallback to column B
                
        except:
            continue

        if pd.isna(name): continue

        # Calculations
        sum_x1 = sum(parse_cell_value(row[c]) for c in cols_x1)
        count_x2 = sum(parse_cell_value(row[c]) for c in cols_x2)
        count_severe = sum(parse_cell_value(row[c]) for c in cols_severe)
        pos_count = sum(parse_cell_value(row[c]) for c in cols_pos)

        total_before = sum_x1 + (2 * count_x2)
        reductions = math.floor(pos_count / 4)
        final_score = max(0, total_before - reductions)
        
        grade, code, note = get_final_grade(final_score, count_severe)

        results.append({
            'שם התלמיד': name,
            'ת.ז.': str(int(student_id)) if pd.notnull(student_id) and student_id != 0 else '',
            'אירועים רגילים': sum_x1,
            'אירועים כפולים': count_x2,
            'חיזוקים': pos_count,
            'קיזוז': reductions,
            'ניקוד סופי': final_score,
            'ציון תעודה': grade,
            'קוד משו"ב': code,
            'הערות': note
        })

    return pd.DataFrame(results)

# --- UI Layout ---

st.set_page_config(page_title="מחשבון התנהגות", layout="wide")

# Hebrew Support CSS
st.markdown("""
<style>
    .stApp { direction: rtl; text-align: right; }
    h1, h2, h3, p, div, label, .stMarkdown, .stButton { text-align: right !important; }
    .stDataFrame { direction: ltr; } 
</style>
""", unsafe_allow_html=True)

st.title("📊 מחשבון אוטומטי - ציוני התנהגות")
st.markdown("נא להעלות את קובץ האקסל מהמשו\"ב (מונה כללי).")

uploaded_file = st.file_uploader("גרור לכאן קובץ", type=['xlsx', 'csv'])

if uploaded_file:
    with st.spinner('מעבד נתונים...'):
        try:
            df_result = process_file(uploaded_file)
            
            st.success(f"עובדו בהצלחה {len(df_result)} תלמידים")
            
            # Display Table
            st.dataframe(df_result)

            # Excel Download
            buffer = io.BytesIO()
            with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
                df_result.to_excel(writer, index=False, sheet_name='ציונים')
                # Adjust column width for Hebrew readability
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