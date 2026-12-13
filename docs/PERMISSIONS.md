# ITAMS Permissions Documentation | User Access Control Guide

এই Documentation-এ Django IT Asset Management System (ITAMS)-এর Authentication, User Roles, Module Permissions এবং Access Control System বিস্তারিতভাবে ব্যাখ্যা করা হয়েছে।

এর উদ্দেশ্য হলো Super Administrator কীভাবে User Access পরিচালনা করবেন এবং Normal User কীভাবে নির্ধারিত Permission অনুযায়ী Application ব্যবহার করবেন তা বোঝানো।

---

# 1. Introduction | পরিচিতি

## 1.1 What is Permission Management?

Permission Management হলো Application-এর এমন একটি ব্যবস্থা, যার মাধ্যমে নির্ধারণ করা হয় একজন User কোন Module দেখতে পারবেন এবং কোন কাজগুলো করতে পারবেন।

উদাহরণ:

- একজন User Employee List দেখতে পারবেন।
- অন্য একজন User Employee তৈরি ও Update করতে পারবেন।
- একজন IT Support Staff Helpdesk Ticket পরিচালনা করতে পারবেন।
- একজন Report Viewer শুধু অনুমোদিত Reports দেখতে পারবেন।

সব User-কে একই ধরনের Access দেওয়ার প্রয়োজন হয় না।

## 1.2 Why is Permission Management Important?

Permission Management ব্যবহার করার প্রধান কারণ:

1. **Data Protection:** অনুমোদনহীন User-এর Data Access সীমিত করা।
2. **Access Control:** User অনুযায়ী Module Access নির্ধারণ করা।
3. **Responsibility:** প্রত্যেক User-এর কাজের সীমা নির্ধারণ করা।
4. **Accountability:** গুরুত্বপূর্ণ কাজের দায়িত্ব নির্দিষ্ট User-এর মধ্যে সীমাবদ্ধ রাখা।
5. **Organization Management:** Department বা Job Responsibility অনুযায়ী Access দেওয়া।

---

# 2. User Roles | User-এর ধরন

ITAMS-এ প্রধানত দুই ধরনের User Access Model রয়েছে।

## 2.1 Super Administrator

Super Administrator হলো Application-এর সর্বোচ্চ Administrative Access-সম্পন্ন User।

Django-তে Superuser Account ব্যবহার করে এই Administrative Access পাওয়া যায়।

**Super Administrator-এর দায়িত্ব:**

- User Account পরিচালনা করা।
- Normal User তৈরি করা।
- User Permission নির্ধারণ করা।
- Management Module পরিচালনা করা।
- প্রয়োজনীয় Reports দেখা।
- Administrative Activity পর্যবেক্ষণ করা।
- Application-এর গুরুত্বপূর্ণ Configuration পরিচালনা করা।

**Important:** Superuser-এর Access সাধারণ Normal User Permission-এর মতো সীমাবদ্ধ নয়। তবে Application-এর প্রতিটি Action-এর কার্যকারিতা সংশ্লিষ্ট Implementation-এর ওপর নির্ভর করে।

## 2.2 Normal User

Normal User হলো এমন একজন Application User, যাকে Administrator নির্দিষ্ট Permission প্রদান করেন।

Normal User-এর Access তার অনুমোদিত Module এবং Action অনুযায়ী নির্ধারিত হয়।

উদাহরণ:

- Employee Module-এ View Permission।
- Asset Module-এ View এবং Add Permission।
- Assignment Module-এ View এবং Edit Permission।
- Helpdesk Module-এ Ticket View এবং Add Permission।

Normal User প্রয়োজনীয় Permission ছাড়া Restricted Action ব্যবহার করতে পারবেন না।

---

# 3. Authentication | User Login System

## 3.1 What is Authentication?

Authentication হলো User-এর পরিচয় যাচাই করার Process।

ITAMS-এ Django Authentication System ব্যবহার করে User Login পরিচালনা করা হয়।

## 3.2 Login Process

1. User Login Page খুলবেন।
2. Username প্রদান করবেন।
3. Password প্রদান করবেন।
4. Login Button-এ Click করবেন।
5. Django User Credentials যাচাই করবে।
6. Credentials সঠিক এবং Account Access অনুমোদিত হলে User Login করবেন।

## 3.3 Logout Process

1. Logged-in অবস্থায় Logout Action নির্বাচন করুন।
2. Application Session শেষ হবে।
3. User Login Page-এ ফিরে যাবেন।

## 3.4 Active and Inactive Accounts

User Account Active না থাকলে Login Access বাধাগ্রস্ত হতে পারে।

Administrator-এর দায়িত্ব হলো প্রয়োজন অনুযায়ী User Account Active বা Inactive রাখা।

---

# 4. Permission Structure | Permission-এর ধরন

ITAMS-এর Permission System Module এবং Action অনুযায়ী Access নিয়ন্ত্রণ করে।

## 4.1 Module-Based Permission

প্রতিটি Business Module-এর জন্য আলাদা Permission Group রয়েছে।

উদাহরণ:

- Employees
- Assets
- Assignments
- Helpdesk
- Maintenance
- Vendors
- Reports
- Activity Logs

একটি Module-এর Permission থাকলেই অন্য Module-এর Access স্বয়ংক্রিয়ভাবে পাওয়া যায় না।

## 4.2 Action-Based Permission

একটি Module-এর মধ্যে বিভিন্ন Action-এর জন্য আলাদা Permission থাকতে পারে।

| Action | Meaning | Example |
|---|---|---|
| View | Data দেখা | Employee List দেখা |
| Add | নতুন Record তৈরি | Employee তৈরি |
| Edit | Existing Data পরিবর্তন | Employee Update |
| Delete | Record মুছে ফেলা | Employee Delete |

**Example:**

কোনো User-এর Employee Module-এ শুধু View Permission থাকলে তিনি Employee Information দেখতে পারবেন, কিন্তু নতুন Employee তৈরি, Update বা Delete করতে পারবেন না।

---

# 5. Module Permission Reference | Module অনুযায়ী Permission

নিচে ITAMS-এর প্রধান Module এবং তাদের Permission-এর উদ্দেশ্য দেওয়া হলো।

| Module | View | Add | Edit | Delete |
|---|---|---|---|---|
| Employees | Employee দেখা | Employee তৈরি | Employee Update | Employee Delete |
| Assets | Asset দেখা | Asset তৈরি | Asset Update | Asset Delete |
| Assignments | Assignment দেখা | Assignment তৈরি | Assignment Update | Assignment Delete |
| Helpdesk | Ticket দেখা | Ticket তৈরি | Ticket Update | Ticket Delete |
| Maintenance | Maintenance Record দেখা | Record তৈরি | Record Update | Record Delete |
| Vendors | Vendor দেখা | Vendor তৈরি | Vendor Update | Vendor Delete |

**Note:** এটি Permission-এর Conceptual Reference। কোনো নির্দিষ্ট Action-এর বাস্তব Access সংশ্লিষ্ট App-এর Permission Definition এবং View-Level Authorization অনুযায়ী নির্ধারিত হবে।

## 5.1 Reports Permission

Reports Module-এর জন্য Report Viewing Permission প্রয়োজন।

Report-এর ধরন অনুযায়ী সংশ্লিষ্ট Module-এর Permission-ও প্রয়োজন হতে পারে।

উদাহরণ:

Helpdesk Report দেখার জন্য:
- `reports.view_reports`
- `helpdesk.view_supportticket`

এই দুটি Permission প্রয়োজন।

## 5.2 Activity Logs Permission

Activity Logs-এর Access সংশ্লিষ্ট Module Permission এবং View-Level Authorization অনুযায়ী নিয়ন্ত্রিত হয়।

## 5.3 Dashboard Access

Dashboard-এ কোন Information দেখা যাবে তা User-এর Access এবং Dashboard Implementation অনুযায়ী নির্ধারিত হতে পারে।

---

# 6. How to Create a Normal User | নতুন User তৈরি

Super Administrator নতুন User Account তৈরি করতে পারবেন।

Steps:

1. Super Administrator Account দিয়ে Login করুন।
2. User Management Section খুলুন।
3. Add User নির্বাচন করুন।
4. Username প্রদান করুন।
5. Email Address প্রদান করুন।
6. Password Set করুন।
7. প্রয়োজনীয় Account Information পূরণ করুন।
8. User Save করুন।
9. User List-এ নতুন Account যাচাই করুন।

**Expected Result:** নতুন User Account তৈরি হবে।

---

# 7. How to Assign Permissions | Permission প্রদান

Normal User-কে কাজের দায়িত্ব অনুযায়ী Permission প্রদান করতে হবে।

Steps:

1. Super Administrator হিসেবে Login করুন।
2. User Management Section খুলুন।
3. যে User-কে Permission দিতে চান তাকে নির্বাচন করুন।
4. Permission Management Interface খুলুন।
5. প্রয়োজনীয় Module নির্বাচন করুন।
6. প্রয়োজনীয় Action নির্বাচন করুন।
7. Permission Save করুন।
8. User Account দিয়ে Login করে Access যাচাই করুন।

**Example: IT Support Staff**

একজন IT Support Staff-এর জন্য প্রয়োজন অনুযায়ী নিচের Permission দেওয়া যেতে পারে:

| Module | Suggested Access |
|---|---|
| Employees | View |
| Assets | View |
| Assignments | View |
| Helpdesk | View, Add, Edit |
| Maintenance | View, Add, Edit |
| Reports | প্রয়োজন অনুযায়ী View |

এটি একটি Example Permission Plan। প্রতিষ্ঠানের দায়িত্ব এবং Application-এর বাস্তব Permission Interface অনুযায়ী Access নির্ধারণ করতে হবে।

---

# 8. Recommended Permission Profiles | দায়িত্ব অনুযায়ী Permission পরিকল্পনা

নিচে কয়েকটি সম্ভাব্য User Profile-এর উদাহরণ দেওয়া হলো।

## 8.1 IT Asset Manager

**Responsibilities:**
- Asset Inventory পরিচালনা।
- Employee-কে Asset Assign করা।
- Asset Return Track করা।
- Maintenance Information দেখা।

Suggested Access:

| Module | Suggested Permission |
|---|---|
| Employees | View |
| Assets | View, Add, Edit |
| Assignments | View, Add, Edit |
| Maintenance | View |
| Reports | View |

## 8.2 IT Support Technician

**Responsibilities:**
- Helpdesk Ticket পরিচালনা।
- Hardware এবং Software Problem সমাধান।
- Maintenance Activity Update করা।

Suggested Access:

| Module | Suggested Permission |
|---|---|
| Assets | View |
| Helpdesk | View, Add, Edit |
| Maintenance | View, Add, Edit |
| Reports | প্রয়োজন অনুযায়ী View |

## 8.3 HR Staff

**Responsibilities:**
- Employee Information পরিচালনা।
- Employee Record Update করা।

Suggested Access:

| Module | Suggested Permission |
|---|---|
| Employees | View, Add, Edit |
| Assets | প্রয়োজন অনুযায়ী View |
| Assignments | View |

## 8.4 Management / Report Viewer

**Responsibilities:**
- Business Overview দেখা।
- Asset এবং Employee Report পর্যালোচনা।
- Operational Performance পর্যবেক্ষণ।

Suggested Access:

| Module | Suggested Permission |
|---|---|
| Employees | View |
| Assets | View |
| Assignments | View |
| Reports | প্রয়োজনীয় Report Access |
| Dashboard | অনুমোদিত Dashboard Access |

**Important:** এগুলো Recommended Permission Profiles, Application-এর Built-in Fixed Roles নয়।

---

# 9. Permission Enforcement | Permission কীভাবে কার্যকর হয়

Permission শুধু Sidebar থেকে কোনো Link Hide করার বিষয় নয়। Backend থেকেও User-এর Access যাচাই করতে হয়।

ITAMS-এ Permission System-এর বিভিন্ন অংশ:

## 9.1 Sidebar Visibility

User-এর Permission অনুযায়ী Sidebar-এর Module Link প্রদর্শিত বা লুকানো হতে পারে।

উদাহরণ:

- Helpdesk View বা Add Permission থাকলে Helpdesk Link দেখা যেতে পারে।
- Reports Access না থাকলে Reports Link দেখা নাও যেতে পারে।

## 9.2 View-Level Authorization

Django View-এর মধ্যে Login এবং Permission Check ব্যবহার করা হয়।

এতে সরাসরি URL লিখেও অনুমোদনহীন User Restricted Page Access করতে পারেন না।

## 9.3 Object-Level Restrictions

কিছু Module-এ User কোন Record দেখতে বা পরিবর্তন করতে পারবেন সেটিও View Logic দ্বারা নিয়ন্ত্রিত হতে পারে।

উদাহরণ:

- সাধারণ Helpdesk User নিজের Ticket দেখতে পারবেন।
- Ticket Manager অনুমোদিত Scope অনুযায়ী একাধিক User-এর Ticket পরিচালনা করতে পারবেন।

## 9.4 Superuser Access

Application-এর Permission Helper এবং Superuser Check অনুযায়ী Superuser-এর Administrative Access নির্ধারিত হয়।

---

# 10. Important Helpdesk Permission Rules

Helpdesk Module-এ Ticket Management-এর জন্য বিশেষ Access Rule রয়েছে।

## 10.1 Ticket Owner

Ticket-এর Owner সাধারণত নিজের Ticket দেখতে এবং Comment করতে পারেন।

Resolved Ticket হলে Owner-এর জন্য Ticket Close করার Workflow থাকতে পারে।

## 10.2 Ticket Manager

Ticket Management Permission থাকা User:

- একাধিক Ticket দেখতে পারেন।
- Ticket Assign করতে পারেন।
- Ticket Status পরিবর্তন করতে পারেন।
- Ticket Management করতে পারেন।

## 10.3 Technician

Technician হিসেবে দায়িত্ব পাওয়া User Ticket-এর Assigned Work পরিচালনা করেন।

তবে Technician-এর প্রতিটি Action-এর Access সংশ্লিষ্ট Permission এবং View Logic অনুযায়ী নির্ধারিত হয়।

---

# 11. Permission Testing | Permission যাচাই

Permission পরিবর্তনের পর অবশ্যই Test করতে হবে।

## Test 1: View Permission

1. একটি Normal User তৈরি করুন।
2. শুধু একটি Module-এর View Permission দিন।
3. User হিসেবে Login করুন।
4. সংশ্লিষ্ট Module খুলুন।
5. List দেখতে পারছেন কি না যাচাই করুন।

## Test 2: Add Permission

1. User-কে Add Permission দিন।
2. সংশ্লিষ্ট Module খুলুন।
3. Create Form ব্যবহার করুন।
4. নতুন Record Save করুন।
5. Record তৈরি হয়েছে কি না যাচাই করুন।

## Test 3: Edit Permission

1. User-কে Edit Permission দিন।
2. একটি Existing Record খুলুন।
3. Information পরিবর্তন করুন।
4. Save করুন।
5. পরিবর্তন সংরক্ষিত হয়েছে কি না দেখুন।

## Test 4: Delete Permission

1. User-কে Delete Permission দিন।
2. Test Record নির্বাচন করুন।
3. Delete Action ব্যবহার করুন।
4. Confirmation সম্পন্ন করুন।
5. Record Delete হয়েছে কি না যাচাই করুন।

## Test 5: Unauthorized Access

1. এমন একটি User Account ব্যবহার করুন যার সংশ্লিষ্ট Permission নেই।
2. Browser-এ Restricted URL সরাসরি লিখুন।
3. Access Denied অথবা উপযুক্ত Permission Response পাওয়া যাচ্ছে কি না যাচাই করুন।

**Important:** শুধু Sidebar থেকে Link Hide হলেই Permission Protection সম্পূর্ণ হয়েছে বলা যায় না। Backend Authorization-ও পরীক্ষা করতে হবে।

---

# 12. Best Practices | Permission ব্যবহারের নিয়ম

1. User-কে প্রয়োজনের অতিরিক্ত Permission দেবেন না।
2. Administrative Account সীমিত রাখুন।
3. User-এর দায়িত্ব পরিবর্তন হলে Permission Review করুন।
4. Inactive User Account Disable করুন।
5. Permission পরিবর্তনের পর Test করুন।
6. Helpdesk Ticket-এর Ownership এবং Manager Access যাচাই করুন।
7. Reports-এর জন্য সংশ্লিষ্ট Module Permission বিবেচনা করুন।
8. Delete Permission দেওয়ার আগে প্রয়োজনীয় Data Relationship যাচাই করুন।
9. Shared Account ব্যবহার না করে Individual User Account ব্যবহার করুন।
10. Administrative Activity নিয়মিত Review করুন।

---

# 13. Troubleshooting | সাধারণ সমস্যা

## Problem 1: User Cannot See a Module

Possible Causes:
- User-এর View Permission নেই।
- User-এর Add Permission-ও নেই।
- Account Active নয়।

Solution:
1. User Management খুলুন।
2. সংশ্লিষ্ট User নির্বাচন করুন।
3. Module Permission যাচাই করুন।
4. প্রয়োজনীয় Permission প্রদান করুন।

## Problem 2: User Can View but Cannot Add

Possible Cause:

User-এর View Permission আছে, কিন্তু Add Permission নেই।

Solution:

প্রয়োজন অনুযায়ী Add Permission প্রদান করুন।

## Problem 3: User Gets Permission Denied

Possible Causes:
- Required Permission নেই।
- সংশ্লিষ্ট Report-এর জন্য একাধিক Permission প্রয়োজন।
- User-এর Account Access সীমাবদ্ধ।

Solution:

1. User Permission যাচাই করুন।
2. সংশ্লিষ্ট Module Permission যাচাই করুন।
3. Report-এর প্রয়োজনীয় Permission যাচাই করুন।

## Problem 4: User Cannot See Other Users' Tickets

Possible Cause:

Helpdesk Ticket Ownership Restriction কার্যকর রয়েছে।

Solution:

প্রয়োজন হলে অনুমোদিত Ticket Manager Permission প্রদান করুন।

---

# 14. Conclusion | উপসংহার

ITAMS Permission Management System-এর মাধ্যমে User-এর দায়িত্ব অনুযায়ী Application Access নিয়ন্ত্রণ করা যায়।

Super Administrator User Account এবং Permission পরিচালনা করেন। Normal User তার অনুমোদিত Module এবং Action ব্যবহার করেন।

সঠিক Permission Management Application-এর Data Protection, Accountability এবং Organized Management নিশ্চিত করতে সাহায্য করে।

**Related Documentation:**

- [README](../README.md)
- [Installation Guide](INSTALLATION.md)
- [User Guide](USER_GUIDE.md)
- [Features Documentation](FEATURES.md)
- [Database Documentation](DATABASE.md)
- [Reports Documentation](REPORTS.md)
- [Development Guide](DEVELOPMENT.md)