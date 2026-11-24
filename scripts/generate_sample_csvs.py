"""
Generates rich, realistic sample CSV datasets in static/samples/ for ShopScope CSV Analytics.
"""
import os
import csv
import random
from datetime import datetime, timedelta

SAMPLES_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'samples')
os.makedirs(SAMPLES_DIR, exist_ok=True)

def generate_sales_data():
    file_path = os.path.join(SAMPLES_DIR, 'sales_data.csv')
    regions = ['North', 'South', 'East', 'West', 'Central']
    categories = ['Electronics', 'Fashion & Apparel', 'Home & Kitchen', 'Books & Stationery', 'Beauty & Health']
    customer_types = ['Retail', 'Corporate', 'Wholesale', 'Direct Consumer']
    payments = ['UPI', 'Credit Card', 'Net Banking', 'Debit Card', 'Cash on Delivery']
    
    start_date = datetime(2024, 1, 1)
    
    rows = []
    for i in range(1, 81):
        order_id = f"ORD-2024-{1000 + i}"
        date = (start_date + timedelta(days=i * 4 + random.randint(0, 3))).strftime('%Y-%m-%d')
        region = random.choice(regions)
        category = random.choice(categories)
        cust_type = random.choice(customer_types)
        units = random.randint(1, 25)
        
        if category == 'Electronics':
            unit_price = round(random.uniform(500, 15000), 2)
        elif category == 'Fashion & Apparel':
            unit_price = round(random.uniform(250, 3500), 2)
        elif category == 'Home & Kitchen':
            unit_price = round(random.uniform(300, 5000), 2)
        elif category == 'Books & Stationery':
            unit_price = round(random.uniform(100, 800), 2)
        else:
            unit_price = round(random.uniform(150, 1800), 2)
            
        revenue = round(units * unit_price, 2)
        profit_margin = round(random.uniform(0.12, 0.38), 2)
        payment = random.choice(payments)
        
        rows.append({
            'Order_ID': order_id,
            'Date': date,
            'Region': region,
            'Product_Category': category,
            'Customer_Type': cust_type,
            'Units_Sold': units,
            'Unit_Price': unit_price,
            'Revenue': revenue,
            'Profit_Margin': profit_margin,
            'Payment_Method': payment
        })
        
    with open(file_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {file_path} with {len(rows)} rows.")

def generate_student_data():
    file_path = os.path.join(SAMPLES_DIR, 'student_performance.csv')
    first_names = ['Aarav', 'Ananya', 'Rohan', 'Priya', 'Kabir', 'Isha', 'Vikram', 'Neha', 'Aditya', 'Sanya',
                   'Rahul', 'Pooja', 'Arjun', 'Riya', 'Karan', 'Meera', 'Dev', 'Tanvi', 'Siddharth', 'Diya']
    last_names = ['Sharma', 'Verma', 'Patel', 'Reddy', 'Singh', 'Gupta', 'Mehta', 'Nair', 'Kumar', 'Joshi']
    grades = ['Grade 9', 'Grade 10', 'Grade 11', 'Grade 12']
    
    rows = []
    for i in range(1, 61):
        student_id = f"STU-{202400 + i}"
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        gender = 'Female' if i % 2 == 0 else 'Male'
        grade = random.choice(grades)
        attendance = round(random.uniform(70.0, 99.5), 1)
        math = random.randint(45, 100)
        science = random.randint(50, 100)
        english = random.randint(55, 98)
        study_hours = round(random.uniform(4.0, 24.0), 1)
        
        avg_score = (math + science + english) / 3.0
        if avg_score >= 85:
            final_grade = 'A'
        elif avg_score >= 70:
            final_grade = 'B'
        elif avg_score >= 55:
            final_grade = 'C'
        else:
            final_grade = 'D'
            
        rows.append({
            'Student_ID': student_id,
            'Student_Name': name,
            'Gender': gender,
            'Grade_Level': grade,
            'Attendance_Rate': attendance,
            'Math_Score': math,
            'Science_Score': science,
            'English_Score': english,
            'Study_Hours_Per_Week': study_hours,
            'Final_Grade': final_grade
        })
        
    with open(file_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {file_path} with {len(rows)} rows.")

def generate_employee_data():
    file_path = os.path.join(SAMPLES_DIR, 'employee_attrition.csv')
    depts = {
        'Engineering': ['Software Engineer', 'DevOps Specialist', 'QA Engineer', 'Tech Lead'],
        'Sales': ['Sales Executive', 'Account Manager', 'Business Development Rep'],
        'Marketing': ['Content Strategist', 'SEO Specialist', 'Product Marketer'],
        'Human Resources': ['HR Generalist', 'Recruitment Specialist', 'HR Business Partner'],
        'Finance': ['Financial Analyst', 'Accountant', 'Risk Officer']
    }
    
    rows = []
    for i in range(1, 65):
        emp_id = f"EMP-{5000 + i}"
        dept = random.choice(list(depts.keys()))
        role = random.choice(depts[dept])
        years = random.randint(1, 15)
        
        base_sal = 35000 + (years * 6000) + random.randint(-5000, 15000)
        salary = max(30000, base_sal)
        rating = random.choice([3, 4, 4, 5, 2])
        overtime = random.choice(['Yes', 'No', 'No', 'Yes'])
        satisfaction = random.randint(1, 5)
        
        # Attrition probability higher if low satisfaction or high overtime
        attrition_prob = 0.1
        if satisfaction <= 2:
            attrition_prob += 0.35
        if overtime == 'Yes':
            attrition_prob += 0.2
        attrition = 'Yes' if random.random() < attrition_prob else 'No'
        
        rows.append({
            'Employee_ID': emp_id,
            'Department': dept,
            'Job_Role': role,
            'Years_At_Company': years,
            'Monthly_Salary': salary,
            'Performance_Rating': rating,
            'Overtime': overtime,
            'Satisfaction_Score': satisfaction,
            'Attrition': attrition
        })
        
    with open(file_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {file_path} with {len(rows)} rows.")

def generate_finance_data():
    file_path = os.path.join(SAMPLES_DIR, 'finance_transactions.csv')
    acc_types = ['Checking', 'Savings', 'Corporate Current', 'Credit Account']
    categories = ['Utilities', 'Payroll Salary', 'Cloud Services', 'Office Rent', 'Vendor Payments', 'Consulting Income', 'Travel']
    
    start_date = datetime(2024, 1, 1)
    balance = 250000.0
    
    rows = []
    for i in range(1, 75):
        tx_id = f"TXN-8800{i}"
        date = (start_date + timedelta(days=i * 4 + random.randint(0, 2))).strftime('%Y-%m-%d')
        acc_type = random.choice(acc_types)
        cat = random.choice(categories)
        
        if cat in ['Payroll Salary', 'Consulting Income']:
            tx_type = 'Credit'
            amount = round(random.uniform(15000, 85000), 2)
            balance += amount
        else:
            tx_type = 'Debit'
            amount = round(random.uniform(500, 22000), 2)
            balance = max(10000.0, balance - amount)
            
        status = 'Completed' if random.random() > 0.05 else 'Pending'
        
        rows.append({
            'Transaction_ID': tx_id,
            'Date': date,
            'Account_Type': acc_type,
            'Category': cat,
            'Transaction_Type': tx_type,
            'Amount': amount,
            'Balance': round(balance, 2),
            'Status': status
        })
        
    with open(file_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {file_path} with {len(rows)} rows.")

def generate_attendance_data():
    file_path = os.path.join(SAMPLES_DIR, 'attendance_records.csv')
    depts = ['Operations', 'Technology', 'Marketing', 'Support', 'Logistics']
    statuses = ['Present', 'Present', 'Present', 'Late', 'On Leave', 'Half Day']
    
    names = ['Aarav Mehta', 'Sneha Pillai', 'David Ross', 'Fatima Zahra', 'Chen Wei',
             'Priya Nair', 'Vikram Sen', 'Ananya Roy', 'Rajesh Kulkarni', 'Emily Watson']
             
    start_date = datetime(2024, 3, 1)
    rows = []
    rec_id = 1000
    for day in range(1, 15):
        date_str = (start_date + timedelta(days=day)).strftime('%Y-%m-%d')
        for idx, name in enumerate(names):
            rec_id += 1
            emp_id = f"EMP-30{idx+1}"
            dept = depts[idx % len(depts)]
            status = random.choice(statuses)
            
            if status == 'Present':
                check_in = "09:05:00"
                check_out = "18:15:00"
                hours = 8.5
            elif status == 'Late':
                check_in = "10:15:00"
                check_out = "18:30:00"
                hours = 7.7
            elif status == 'Half Day':
                check_in = "09:00:00"
                check_out = "13:30:00"
                hours = 4.5
            else: # On Leave
                check_in = ""
                check_out = ""
                hours = 0.0
                
            rows.append({
                'Record_ID': f"ATT-{rec_id}",
                'Employee_ID': emp_id,
                'Employee_Name': name,
                'Date': date_str,
                'Department': dept,
                'Check_In': check_in,
                'Check_Out': check_out,
                'Total_Hours': hours,
                'Status': status
            })
            
    with open(file_path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Generated {file_path} with {len(rows)} rows.")

if __name__ == '__main__':
    generate_sales_data()
    generate_student_data()
    generate_employee_data()
    generate_finance_data()
    generate_attendance_data()
