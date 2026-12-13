# ITAMS User Guide | সম্পূর্ণ ব্যবহার নির্দেশিকা

এই User Guide-এ Django IT Asset Management System (ITAMS)-এর প্রতিটি প্রধান Module কী কাজ করে, কেন ব্যবহার করতে হয় এবং কীভাবে Step-by-Step ব্যবহার করতে হয় তা বিস্তারিতভাবে বর্ণনা করা হয়েছে।

এই Documentation তৈরি করা হয়েছে IT Administrator, IT Support Staff, Asset Manager এবং সাধারণ Application User-দের জন্য।

---

# 1. Introduction | পরিচিতি

## 1.1 What is this User Guide?

এই Guide-এর উদ্দেশ্য হলো একজন User-কে ITAMS Application ব্যবহার করতে সাহায্য করা।

এখানে Login থেকে শুরু করে Employee Management, Asset Management, Assignment, Maintenance, Helpdesk, Vendor, Reports এবং Activity Logs পর্যন্ত প্রতিটি Module-এর ব্যবহার ব্যাখ্যা করা হয়েছে।

## 1.2 Who Should Use This Guide?

- Super Administrator
- IT Administrator
- IT Support Technician
- Asset Manager
- Normal User
- Management Staff

## 1.3 Before Using the Application

Application ব্যবহার করার আগে নিশ্চিত করুন:

1. ITAMS Application চালু আছে।
2. আপনার একটি User Account রয়েছে।
3. আপনার Account Active আছে।
4. আপনার প্রয়োজনীয় Module-এর Permission রয়েছে।

---

# 2. Login and Dashboard | Login ও Dashboard

## 2.1 How to Login

**Purpose:** নিজের User Account দিয়ে Application-এ প্রবেশ করা।

Steps:

1. Browser খুলুন।
2. ITAMS Application-এর URL লিখুন।
3. Login Page খুলুন।
4. Username এবং Password লিখুন।
5. Login Button-এ Click করুন।
6. সফলভাবে Login হলে আপনার অনুমোদিত Landing Page অথবা Dashboard খুলবে।

**Example URL:**

`http://127.0.0.1:8000/accounts/login/`

**Why Login is Required?**

Application-এর Data এবং Management Features সুরক্ষিত রাখতে Authentication ব্যবহার করা হয়। User-এর Permission অনুযায়ী কোন Section ব্যবহার করতে পারবেন তা নির্ধারিত হয়।

## 2.2 Dashboard ব্যবহার

Dashboard হলো Application-এর Main Overview Page।

**Purpose:** গুরুত্বপূর্ণ Business Information এক জায়গায় দেখা।

Dashboard-এ উপলব্ধ Summary Cards, Charts এবং Overview ব্যবহার করে প্রতিষ্ঠানের বর্তমান অবস্থা বোঝা যায়।

Steps:

1. Login করুন।
2. Dashboard Page খুলুন।
3. Total Employees Card দেখুন।
4. Total Assets Card দেখুন।
5. Available, Assigned, Maintenance এবং Retired Asset-এর Summary দেখুন।
6. Assignment Overview থেকে Active ও Returned Assignment-এর তথ্য দেখুন।
7. Helpdesk বা Maintenance-এর Summary থাকলে সেগুলো পর্যবেক্ষণ করুন।
8. Sidebar থেকে বিস্তারিত তথ্যের জন্য সংশ্লিষ্ট Module খুলুন।

**Example:** Dashboard-এ Assigned Asset বেশি দেখা গেলে Assignment Section খুলে কোন Employee কোন Asset ব্যবহার করছেন তা যাচাই করা যায়।

**Why use Dashboard?**

Management-কে দ্রুত System-এর গুরুত্বপূর্ণ তথ্য বুঝতে সাহায্য করে। প্রতিটি তথ্য আলাদাভাবে খুঁজতে হয় না।

---

# 3. Employee Management | কর্মচারী ব্যবস্থাপনা

## 3.1 Purpose

Employee Management Module-এর মাধ্যমে প্রতিষ্ঠানের Employee Information সংরক্ষণ ও পরিচালনা করা হয়।

এই তথ্য Assignment Management-এও ব্যবহার করা হয়।

## 3.2 View Employee List

Steps:

1. Sidebar থেকে Employees নির্বাচন করুন।
2. Employee List Page খুলুন।
3. Employee ID, Name, Email এবং অন্যান্য উপলব্ধ Information দেখুন।
4. প্রয়োজন হলে Search ব্যবহার করুন।
5. Employee Status অনুযায়ী Filter করুন, যদি Filter উপলব্ধ থাকে।

## 3.3 Add New Employee

Steps:

1. Employees Page খুলুন।
2. Add Employee Button-এ Click করুন।
3. Employee ID লিখুন।
4. First Name লিখুন।
5. Last Name লিখুন।
6. Email Address লিখুন।
7. Phone Number থাকলে লিখুন।
8. Department নির্বাচন বা প্রদান করুন।
9. Employee Status নির্বাচন করুন।
10. Save Button-এ Click করুন।

**Important:** Employee ID এবং Email Unique হতে হবে। একই Employee ID বা Email দিয়ে একাধিক Employee তৈরি করা যাবে না।

## 3.4 Update Employee

Steps:

1. Employee List খুলুন।
2. প্রয়োজনীয় Employee খুঁজুন।
3. সংশ্লিষ্ট Edit Action-এ Click করুন।
4. প্রয়োজনীয় Information পরিবর্তন করুন।
5. Save করুন।
6. Employee List-এ ফিরে Updated Information যাচাই করুন।

## 3.5 Delete Employee

Steps:

1. Employee List খুলুন।
2. সংশ্লিষ্ট Employee-এর Delete Action নির্বাচন করুন।
3. Confirmation Page-এ Employee Information যাচাই করুন।
4. নিশ্চিত হলে Delete করুন।

**Important:** Employee-এর সঙ্গে Assignment বা অন্য Related Record যুক্ত থাকলে Database Relationship অনুযায়ী Delete Operation বাধাগ্রস্ত হতে পারে। Delete করার আগে Related Records যাচাই করুন।

## 3.6 When Should You Use Employee Management?

- নতুন Employee প্রতিষ্ঠানে যোগ দিলে।
- Employee-এর Contact Information পরিবর্তন হলে।
- Department পরিবর্তন হলে।
- Employee-এর Status পরিবর্তন হলে।
- Asset Assign করার জন্য Employee Record প্রয়োজন হলে।

---

# 4. Asset Management | IT Equipment ব্যবস্থাপনা

## 4.1 Purpose

Asset Management Module প্রতিষ্ঠানের সকল IT Equipment-এর Information এবং Current Status পরিচালনা করে।

উদাহরণ: Laptop, Desktop, Monitor, Printer এবং Networking Equipment।

## 4.2 Asset Category Management

Asset Category ব্যবহার করে একই ধরনের Equipment Group করা যায়।

উদাহরণ:

- Laptop
- Desktop
- Monitor
- Printer
- Networking Device

Category ব্যবহারের ফলে Asset List Organized থাকে।

Category Management-এর জন্য Application-এর অনুমোদিত Admin বা Category Management Interface ব্যবহার করুন।

## 4.3 View Asset List

Steps:

1. Sidebar থেকে Assets নির্বাচন করুন।
2. Asset List খুলুন।
3. Asset Tag দেখুন।
4. Asset Name, Category, Brand এবং Model দেখুন।
5. Current Status যাচাই করুন।
6. Search Field ব্যবহার করে নির্দিষ্ট Asset খুঁজুন।

## 4.4 Add New Asset

Steps:

1. Assets Page খুলুন।
2. Add Asset Button-এ Click করুন।
3. Unique Asset Tag লিখুন।
4. Asset Name লিখুন।
5. Asset Category নির্বাচন করুন।
6. Brand লিখুন।
7. Model Number লিখুন।
8. Serial Number লিখুন।
9. Purchase Price লিখুন।
10. Asset Status নির্বাচন করুন।
11. Description থাকলে লিখুন।
12. Save করুন।

**Example:**

| Field | Example |
|---|---|
| Asset Tag | LAP-001 |
| Asset Name | Dell Latitude Laptop |
| Category | Laptop |
| Brand | Dell |
| Model | Latitude |
| Serial Number | SN-10001 |
| Purchase Price | 65000 |
| Status | Available |

এটি শুধু একটি Example Record। আপনার প্রতিষ্ঠানের প্রকৃত Information ব্যবহার করবেন।

## 4.5 Update Asset

Steps:

1. Asset List খুলুন।
2. প্রয়োজনীয় Asset খুঁজুন।
3. Edit Action নির্বাচন করুন।
4. Brand, Model, Price, Description অথবা প্রয়োজনীয় Information পরিবর্তন করুন।
5. Save করুন।
6. Updated Record যাচাই করুন।

**Important:** Assignment বা Maintenance Workflow-এর মাধ্যমে Asset Status পরিবর্তিত হলে সেই Status-কে সরাসরি Edit করার আগে সংশ্লিষ্ট Workflow যাচাই করুন।

## 4.6 Delete Asset

Steps:

1. Asset List খুলুন।
2. Delete Action নির্বাচন করুন।
3. Asset Details যাচাই করুন।
4. Confirmation দিন।

**Important:** কোনো Asset-এর সঙ্গে Assignment বা Maintenance History যুক্ত থাকলে Delete Operation Database Relationship অনুযায়ী বাধাগ্রস্ত হতে পারে। প্রয়োজনীয় History যাচাই না করে Asset Delete করবেন না।

## 4.7 Understand Asset Status

| Status | Meaning | কখন ব্যবহার করবেন |
|---|---|---|
| Available | ব্যবহারযোগ্য এবং Assign করা যাবে | নতুন বা Return হওয়া Asset |
| Assigned | Employee ব্যবহার করছেন | সফল Assignment-এর পর |
| Maintenance | Repair বা Service প্রয়োজন | Maintenance চলাকালে |
| Retired | ব্যবহার থেকে স্থায়ীভাবে বাদ | Asset আর ব্যবহার না করলে |

## 4.8 Search and Filter Assets

Steps:

1. Asset List খুলুন।
2. Search Field-এ Asset Tag লিখুন।
3. অথবা Asset Name, Brand, Model বা Serial Number দিয়ে Search করুন।
4. প্রয়োজন হলে Status Filter ব্যবহার করুন।
5. Result থেকে প্রয়োজনীয় Asset নির্বাচন করুন।

**Why use Asset Search?**

অনেক Asset থাকলে নির্দিষ্ট Equipment দ্রুত খুঁজে পাওয়া যায়।

---

# 5. Assignment Management | Asset প্রদান ও ফেরত

## 5.1 Purpose

Assignment Management Module ব্যবহার করে প্রতিষ্ঠানের IT Equipment Employee-দের কাছে Assign করা হয় এবং Return Information সংরক্ষণ করা হয়।

এটি ITAMS-এর অন্যতম গুরুত্বপূর্ণ Workflow।

## 5.2 View Assignment List

Steps:

1. Sidebar থেকে Assignments নির্বাচন করুন।
2. Assignment List খুলুন।
3. Employee Information দেখুন।
4. Assigned Asset দেখুন।
5. Assigned Date এবং Return Date যাচাই করুন।
6. Assignment Status দেখুন।

## 5.3 Create New Assignment

**Before Creating Assignment:**

- Employee Record থাকতে হবে।
- Asset Record থাকতে হবে।
- Asset Available হতে হবে।
- একই Asset-এর Active Assignment থাকা যাবে না।

Steps:

1. Assignments Page খুলুন।
2. Create Assignment Button-এ Click করুন।
3. Employee নির্বাচন করুন।
4. Available Asset নির্বাচন করুন।
5. Assigned Date দিন।
6. Notes থাকলে লিখুন।
7. Save করুন।
8. Assignment List-এ নতুন Record যাচাই করুন।

**Expected Workflow:**

- নতুন Assignment তৈরি হবে।
- Asset-এর Status Assigned হবে।
- Assignment List-এ Employee এবং Asset Information দেখা যাবে।

## 5.4 Edit Assignment

Steps:

1. Assignment List খুলুন।
2. প্রয়োজনীয় Assignment-এর Edit Action নির্বাচন করুন।
3. অনুমোদিত Information পরিবর্তন করুন।
4. Save করুন।

**Important:** Active Assignment-এর Employee বা Asset পরিবর্তনের ক্ষেত্রে Asset Availability এবং Assignment History যাচাই করা প্রয়োজন।

## 5.5 Return an Asset

Employee কোনো Asset ফেরত দিলে Return Workflow ব্যবহার করতে হবে।

Steps:

1. Assignment List খুলুন।
2. Active Assignment খুঁজুন।
3. সংশ্লিষ্ট Return Action-এ Click করুন।
4. Confirmation Page খুলুন।
5. Assignment এবং Asset Information যাচাই করুন।
6. Return নিশ্চিত করুন।
7. Assignment List-এ Status Returned হয়েছে কি না দেখুন।
8. Asset List-এ Status Available হয়েছে কি না যাচাই করুন।

**Expected Result:**

- Assignment-এর Return Date সংরক্ষিত হবে।
- Assignment আর Active থাকবে না।
- Asset আবার Available হবে, যদি অন্য কোনো Workflow-এর কারণে সেটি Maintenance বা অন্য Status-এ না থাকে।

## 5.6 Assignment Search and Filter

Steps:

1. Assignment List খুলুন।
2. Employee Name অথবা Asset Tag দিয়ে Search করুন।
3. প্রয়োজন অনুযায়ী Status Filter ব্যবহার করুন।
4. Date Filter উপলব্ধ থাকলে প্রয়োজনীয় Date Range নির্বাচন করুন।
5. Result যাচাই করুন।

## 5.7 Why Assignment Management is Important

- কোন Asset কার কাছে আছে জানা যায়।
- Asset Return History সংরক্ষিত থাকে।
- Available Asset শনাক্ত করা সহজ হয়।
- Asset Distribution Track করা যায়।
- Asset Accountability বৃদ্ধি পায়।

---

# 6. IT Helpdesk | Support Ticket Management

## 6.1 Purpose

Helpdesk Module Employee-দের IT-related Problem এবং Support Request পরিচালনা করে।

এটি একটি Ticket-Based Support Workflow।

## 6.2 Ticket Categories

| Category | Example |
|---|---|
| Hardware | Laptop বা Monitor সমস্যা |
| Software | Software Installation বা Error |
| Network | Wi-Fi বা Internet সমস্যা |
| Account | Login বা Account Access সমস্যা |
| Other | অন্যান্য IT Support Request |

## 6.3 Ticket Priority

| Priority | Meaning |
|---|---|
| Low | সাধারণ সমস্যা |
| Medium | মাঝারি গুরুত্ব |
| High | দ্রুত সমাধান প্রয়োজন |
| Critical | অত্যন্ত জরুরি সমস্যা |

## 6.4 Create a Support Ticket

Steps:

1. Sidebar থেকে IT Helpdesk নির্বাচন করুন।
2. Create Ticket Button-এ Click করুন।
3. Ticket Title লিখুন।
4. Category নির্বাচন করুন।
5. Priority নির্বাচন করুন।
6. Problem Description লিখুন।
7. Related Asset থাকলে নির্বাচন করুন।
8. Submit করুন।
9. Ticket Details Page-এ Ticket Information যাচাই করুন।

Ticket তৈরি হলে System একটি Ticket ID তৈরি করে, যা দিয়ে Ticket শনাক্ত করা যায়।

## 6.5 View Ticket List

Steps:

1. Helpdesk Page খুলুন।
2. Ticket List দেখুন।
3. Ticket ID এবং Title যাচাই করুন।
4. Priority এবং Status দেখুন।
5. প্রয়োজনীয় Ticket খুলুন।

Manager-রা অনুমোদিত Scope অনুযায়ী একাধিক User-এর Ticket দেখতে পারেন। সাধারণ User নিজের Ticket দেখতে পারবেন।

## 6.6 Assign a Technician

এই কাজটি Ticket Management Permission থাকা IT Manager বা অনুমোদিত User করবেন।

Steps:

1. Ticket Details খুলুন।
2. Technician Assignment Field নির্বাচন করুন।
3. উপযুক্ত Technician নির্বাচন করুন।
4. প্রয়োজনীয় Status Update করুন।
5. Save করুন।

Technician Assignment-এর ফলে দায়িত্বপ্রাপ্ত ব্যক্তি নির্ধারণ করা সহজ হয়।

## 6.7 Update Ticket Status

সাধারণ Ticket Workflow:

`Open → Assigned → In Progress → Pending → Resolved → Closed`

এটি একটি সম্ভাব্য Workflow; সব Ticket-কে প্রতিটি Status অতিক্রম করতেই হবে এমন নয়।

Steps:

1. Ticket Details খুলুন।
2. বর্তমান Status যাচাই করুন।
3. প্রয়োজনীয় Status নির্বাচন করুন।
4. Resolution Notes প্রয়োজন হলে লিখুন।
5. Update করুন।
6. Ticket Details-এ Updated Status যাচাই করুন।

## 6.8 Add Ticket Comment

Steps:

1. Ticket Details Page খুলুন।
2. Comment Section খুঁজুন।
3. Comment লিখুন।
4. Submit করুন।
5. Comment History যাচাই করুন।

Comment-এর মাধ্যমে Employee এবং IT Team একই Ticket-এর মধ্যে প্রয়োজনীয় তথ্য আদান-প্রদান করতে পারেন।

## 6.9 Resolve and Close Ticket

**Resolve:**

1. Technician সমস্যার সমাধান করবেন।
2. Resolution Notes লিখবেন।
3. Ticket Status Resolved করবেন।
4. Employee Ticket Details থেকে Resolution দেখতে পারবেন।

**Close:**

1. Resolved Ticket খুলুন।
2. Resolution যাচাই করুন।
3. প্রয়োজন অনুযায়ী Close Action ব্যবহার করুন।
4. Ticket Closed হয়েছে কি না যাচাই করুন।

## 6.10 Why Helpdesk is Important

- Employee Support Request Track করা যায়।
- Technician-এর দায়িত্ব নির্ধারণ করা যায়।
- Ticket Priority অনুযায়ী সমস্যা পরিচালনা করা যায়।
- Resolution History সংরক্ষিত থাকে।
- Support Team-এর কাজ Organized হয়।

---

# 7. Maintenance Management | Asset Repair ও Maintenance

## 7.1 Purpose

Maintenance Module ব্যবহার করে IT Equipment-এর Repair, Servicing এবং Maintenance Activity সংরক্ষণ করা হয়।

## 7.2 When to Use Maintenance?

উদাহরণ:

- Laptop চালু হচ্ছে না।
- Desktop-এর Hardware সমস্যা হয়েছে।
- Printer Repair প্রয়োজন।
- Network Equipment Service প্রয়োজন।
- Equipment-এর Performance কমে গেছে।

## 7.3 Create Maintenance Record

Steps:

1. Sidebar থেকে Maintenance নির্বাচন করুন।
2. নতুন Maintenance Record তৈরি করার Option নির্বাচন করুন।
3. সংশ্লিষ্ট Asset নির্বাচন করুন।
4. Maintenance Date দিন।
5. Problem Description লিখুন।
6. প্রয়োজনীয় Notes বা Details দিন।
7. Save করুন।
8. Maintenance List অথবা History-তে Record যাচাই করুন।

## 7.4 View Maintenance History

Steps:

1. Maintenance Section খুলুন।
2. প্রয়োজনীয় Maintenance Record খুঁজুন।
3. Asset Information দেখুন।
4. Previous Maintenance Details যাচাই করুন।
5. প্রয়োজন হলে সংশ্লিষ্ট Asset-এর Maintenance History খুলুন।

## 7.5 Asset Status and Maintenance

Maintenance চলাকালে Asset Status Maintenance হওয়া প্রয়োজন।

Maintenance সম্পন্ন হওয়ার পর Asset-এর প্রকৃত অবস্থা অনুযায়ী পরবর্তী Status নির্ধারণ করতে হবে।

**Important:** Maintenance Workflow-এর মাধ্যমে Status পরিবর্তন হলে Asset List-এ সেই পরিবর্তন যাচাই করুন।

---

# 8. Vendor and Purchase Management | Supplier ও Purchase

## 8.1 Purpose

এই Module প্রতিষ্ঠানের IT Equipment Supplier এবং Purchase Information সংরক্ষণ করে।

## 8.2 Add a Vendor

Steps:

1. Sidebar থেকে Vendors নির্বাচন করুন।
2. Add Vendor Button-এ Click করুন।
3. Vendor Name লিখুন।
4. Contact Information প্রদান করুন।
5. Address এবং অন্যান্য প্রয়োজনীয় Details দিন।
6. Save করুন।
7. Vendor List-এ Record যাচাই করুন।

## 8.3 Update Vendor

1. Vendor List খুলুন।
2. প্রয়োজনীয় Vendor খুঁজুন।
3. Edit Action নির্বাচন করুন।
4. Information পরিবর্তন করুন।
5. Save করুন।

## 8.4 Manage Purchase Information

যদি Purchase Management Interface আপনার User Account-এ উপলব্ধ থাকে:

1. Purchase Section অথবা Purchase History খুলুন।
2. নতুন Purchase Record তৈরি করুন।
3. সংশ্লিষ্ট Vendor নির্বাচন করুন।
4. Purchase Information প্রদান করুন।
5. প্রয়োজনীয় Asset বা Purchase Details নির্বাচন করুন।
6. Save করুন।
7. Purchase History-তে Record যাচাই করুন।

## 8.5 View Purchase History

Purchase History URL:

`/vendors/purchases/`

এখানে অনুমোদিত User-রা Purchase Records দেখতে পারবেন।

**Why use Vendor and Purchase Management?**

- Supplier Information সংরক্ষণ করা যায়।
- Purchase History পাওয়া যায়।
- Vendor-related Report তৈরি করা যায়।
- Procurement Information Organized থাকে।

---

# 9. Reports and Analytics | রিপোর্ট তৈরি

## 9.1 Purpose

Reports Module বিভিন্ন Management Module-এর Data থেকে Summary এবং Detailed Report তৈরি করে।

Management এবং IT Team এই Report ব্যবহার করে System-এর অবস্থা বিশ্লেষণ করতে পারে।

## 9.2 Available Reports

| Report | Purpose |
|---|---|
| Employee Report | Employee Information |
| Asset Report | Asset Information ও Status |
| Assignment Report | Assignment এবং Return History |
| Vendor Report | Vendor Information |
| Purchase Report | Purchase Information |
| Helpdesk Report | Ticket এবং Support Performance |

## 9.3 Open Reports Dashboard

Steps:

1. Sidebar থেকে Reports নির্বাচন করুন।
2. Reports Dashboard খুলুন।
3. প্রয়োজনীয় Report Card নির্বাচন করুন।
4. সংশ্লিষ্ট Report Page খুলুন।

## 9.4 Generate a Report

1. প্রয়োজন
