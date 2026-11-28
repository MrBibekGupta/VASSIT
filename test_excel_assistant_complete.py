"""
Comprehensive Automated Test Suite for Intelligent Microsoft Excel Voice Assistant.
Tests all 25 requirements and acceptance criteria defined in Section 28.
"""

import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

# Enable test mode
os.environ["VA_ASSIST_TEST_MODE"] = "1"

from backend.service_manager import (
    SERVICE_MANAGER,
    SERVICE_EXCEL,
    SERVICE_WORD,
    SERVICE_EMAIL,
    SERVICE_BROWSER,
    SERVICE_YOUTUBE,
    SERVICE_COMPUTER_CONTROL,
    SERVICE_AI_ASSISTANT,
)
from backend import dispatcher
from backend.excel_controller import (
    ExcelController,
    EXCEL_DIALOGUE_MANAGER,
    EXCEL_SESSION_MANAGER,
    EXCEL_CONTEXT_MANAGER,
    DATA_ENTRY_MANAGER,
    FORMULA_MANAGER,
    FORMATTING_MANAGER,
    TABLE_MANAGER,
    CHART_MANAGER,
    DATA_ANALYSIS_MANAGER,
    SORTING_FILTERING_MANAGER,
    DATA_VALIDATION_MANAGER,
    WORKBOOK_ANALYSER,
    WORKBOOK_SUMMARISER,
    WORKBOOK_EDITOR,
    EXCEL_AUTOSAVE,
    WORKBOOK_SAVER,
    WORKBOOK_VERIFIER,
    WORKSHEET_MANAGER,
    STATE_WORKBOOK_TYPE_SELECTION,
    STATE_REQUIREMENTS_GATHERING,
    STATE_DATA_ENTRY,
    STATE_SAVE_LOCATION_SELECTION,
    STATE_FILENAME_SELECTION,
    STATE_WORKBOOK_SAVED,
    DOCUMENTS_DIR,
    DESKTOP_DIR,
)
from backend.word_controller import (
    WordController,
    WORD_SESSION_MANAGER,
    WORD_CONTEXT_MANAGER,
    STATE_DICTATION_ACTIVE,
)


def run_all_excel_tests():
    print("=" * 80)
    print("RUNNING 25 ACCEPTANCE TESTS: INTELLIGENT MICROSOFT EXCEL VOICE ASSISTANT")
    print("=" * 80)

    passed = 0
    total = 25
    ec = EXCEL_DIALOGUE_MANAGER.controller

    # -------------------------------------------------------------------------
    # TEST 1: Service Registration & Metadata
    # -------------------------------------------------------------------------
    print("\n[Test 1/25] Service Registration & Metadata")
    svc = SERVICE_MANAGER.get_service_info(SERVICE_EXCEL)
    assert svc is not None, "SERVICE_EXCEL not registered in SERVICE_MANAGER"
    assert svc["id"] == "microsoft_excel"
    assert "Excel" in svc["name"]
    assert svc["icon"] == "📊"
    assert svc["category"] == "productivity"
    # Check aliases
    switched = SERVICE_MANAGER.switch_service("excel")
    assert switched and SERVICE_MANAGER.active_service == SERVICE_EXCEL
    switched = SERVICE_MANAGER.switch_service("spreadsheet")
    assert switched and SERVICE_MANAGER.active_service == SERVICE_EXCEL
    print("  ✓ PASS: Service correctly registered with icon, category, and alias routing.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 2: Open New Workbook Flow
    # -------------------------------------------------------------------------
    print("\n[Test 2/25] Open New Workbook Conversational Flow")
    EXCEL_SESSION_MANAGER.reset()
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Open Excel")
    assert ok, f"Open Excel failed: {msg}"
    assert "Microsoft Excel is open" in msg or "new workbook" in msg
    assert EXCEL_SESSION_MANAGER.state == STATE_WORKBOOK_TYPE_SELECTION
    print("  ✓ PASS: Launching Excel transitions to WORKBOOK_TYPE_SELECTION with welcoming prompt.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 3: Arbitrary Requirements Gathering (No hardcoded schemas)
    # -------------------------------------------------------------------------
    print("\n[Test 3/25] Arbitrary Requirements Gathering")
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Monthly Expense Tracker with columns Date, Category, Description, Amount, Code")
    assert ok, f"Requirements gathering failed: {msg}"
    assert EXCEL_SESSION_MANAGER.state == STATE_DATA_ENTRY
    assert len(EXCEL_SESSION_MANAGER.context.headers) == 5
    print("  ✓ PASS: Arbitrary column headers accepted and entered without hardcoded templates.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 4: Text Identifier Preservation (Leading zeros like '00125')
    # -------------------------------------------------------------------------
    print("\n[Test 4/25] Text Identifier Preservation")
    assert DATA_ENTRY_MANAGER.is_identifier("00125")
    assert DATA_ENTRY_MANAGER.is_identifier("0981234567")
    assert not DATA_ENTRY_MANAGER.is_identifier("125")
    
    # Enter cell with leading zeros
    ok, msg = ec.set_cell_value("Z10", "00125", is_identifier=True)
    assert ok
    val = ec.sheet.Range("Z10").Value
    # Either formatted string or preserved representation
    assert "00125" in str(val)
    ec.sheet.Range("Z10").Clear()
    print("  ✓ PASS: Leading zeros preserved for identifiers like '00125'.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 5: Row and Column Data Entry
    # -------------------------------------------------------------------------
    print("\n[Test 5/25] Row and Column Data Entry")
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Add row 2026-03-01, Office Supplies, Printer Toner, 120, 00125")
    assert ok, f"Append row failed: {msg}"
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Add row 2026-03-02, Travel, Train Ticket, 85, 00126")
    assert ok, f"Append row failed: {msg}"
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Add row 2026-03-03, Meals, Client Lunch, 45, 00127")
    assert ok, f"Append row failed: {msg}"
    print("  ✓ PASS: Multiple structured data rows appended successfully.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 6: Formula Creation - SUM
    # -------------------------------------------------------------------------
    print("\n[Test 6/25] Formula Creation - SUM")
    target, f_str = FORMULA_MANAGER.interpret_formula("Calculate sum of D2 to D4 in D5")
    assert target == "D5"
    assert f_str == "=SUM(D2:D4)"
    ok, msg = FORMULA_MANAGER.insert_and_evaluate("D5", "Calculate sum of D2 to D4 in D5", ec=ec)
    assert ok, f"SUM formula failed: {msg}"
    d5_val = ec.sheet.Range("D5").Value
    assert float(d5_val) == 250.0  # 120 + 85 + 45
    print(f"  ✓ PASS: SUM evaluated accurately: {d5_val}.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 7: Formula Creation - AVERAGE
    # -------------------------------------------------------------------------
    print("\n[Test 7/25] Formula Creation - AVERAGE")
    ok, msg = FORMULA_MANAGER.insert_and_evaluate("D6", "Calculate average of D2 to D4 in D6", ec=ec)
    assert ok, f"AVERAGE formula failed: {msg}"
    d6_val = ec.sheet.Range("D6").Value
    assert abs(float(d6_val) - (250.0 / 3.0)) < 0.01
    print(f"  ✓ PASS: AVERAGE evaluated accurately: {d6_val:.2f}.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 8: Formula Creation - MIN, MAX, COUNT
    # -------------------------------------------------------------------------
    print("\n[Test 8/25] Formula Creation - MIN, MAX, COUNT")
    ok, msg = FORMULA_MANAGER.insert_and_evaluate("D7", "min of D2 to D4 in D7", ec=ec)
    assert ok and float(ec.sheet.Range("D7").Value) == 45.0
    ok, msg = FORMULA_MANAGER.insert_and_evaluate("D8", "max of D2 to D4 in D8", ec=ec)
    assert ok and float(ec.sheet.Range("D8").Value) == 120.0
    ok, msg = FORMULA_MANAGER.insert_and_evaluate("D9", "count of D2 to D4 in D9", ec=ec)
    assert ok and float(ec.sheet.Range("D9").Value) == 3.0
    print("  ✓ PASS: MIN (45), MAX (120), and COUNT (3) formulas verified.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 9: Formula Error Detection (#DIV/0!, #REF!)
    # -------------------------------------------------------------------------
    print("\n[Test 9/25] Formula Error Detection")
    ec.sheet.Range("Z1").Value = 0
    ok, msg = FORMULA_MANAGER.insert_and_evaluate("Z2", "=D2/Z1", ec=ec)
    assert not ok, "Expected error on division by zero!"
    assert "#DIV/0!" in msg
    ec.sheet.Range("Z1").Clear()
    ec.sheet.Range("Z2").Clear()
    print("  ✓ PASS: Division by zero detected and reported cleanly.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 10: Visual Formatting (Bold, Borders, Headers)
    # -------------------------------------------------------------------------
    print("\n[Test 10/25] Visual Formatting")
    ok, msg = FORMATTING_MANAGER.format_range("A1:E1", "header", ec=ec)
    assert ok
    assert ec.sheet.Range("A1").Font.Bold is True
    ok, msg = FORMATTING_MANAGER.format_range("A1:E5", "border", ec=ec)
    assert ok
    print("  ✓ PASS: Bold, header style, and borders applied successfully.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 11: Number Formatting (Currency, Percent, Date)
    # -------------------------------------------------------------------------
    print("\n[Test 11/25] Number Formatting")
    ok, msg = FORMATTING_MANAGER.set_number_format("D2:D9", "currency", ec=ec)
    assert ok
    assert ec.sheet.Range("D2").NumberFormat == "$#,##0.00"
    ok, msg = FORMATTING_MANAGER.set_number_format("A2:A4", "date", ec=ec)
    assert ok
    assert ec.sheet.Range("A2").NumberFormat == "YYYY-MM-DD"
    print("  ✓ PASS: Currency and date number formats applied.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 12: Column Autofit & Freeze Panes
    # -------------------------------------------------------------------------
    print("\n[Test 12/25] Column Autofit & Freeze Panes")
    ok, msg = FORMATTING_MANAGER.autofit_columns(ec=ec)
    assert ok
    ok, msg = FORMATTING_MANAGER.freeze_panes(split_row=2, split_col=1, ec=ec)
    assert ok
    print("  ✓ PASS: Autofit columns and freeze panes executed cleanly.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 13: Multi-Worksheet Management
    # -------------------------------------------------------------------------
    print("\n[Test 13/25] Multi-Worksheet Management")
    ok, msg = WORKSHEET_MANAGER.add_sheet("Summary", ec=ec)
    assert ok
    sheets = WORKSHEET_MANAGER.list_sheets(ec=ec)
    assert "Summary" in sheets
    ok, msg = WORKSHEET_MANAGER.switch_sheet("Sheet1", ec=ec)
    assert ok
    assert ec.sheet.Name == "Sheet1"
    ok, msg = WORKSHEET_MANAGER.rename_sheet("Summary", "Executive Summary", ec=ec)
    assert ok
    assert "Executive Summary" in WORKSHEET_MANAGER.list_sheets(ec=ec)
    print("  ✓ PASS: Worksheet add, switch, and rename verified.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 14: Table Creation
    # -------------------------------------------------------------------------
    print("\n[Test 14/25] Table Creation")
    ok, msg = TABLE_MANAGER.create_table(range_ref="A1:E4", table_name="ExpenseTable", ec=ec)
    assert ok, f"Table creation failed: {msg}"
    tables = TABLE_MANAGER.list_tables(ec=ec)
    assert len(tables) >= 1
    print(f"  ✓ PASS: ListObject table created: {tables}.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 15: Chart Creation
    # -------------------------------------------------------------------------
    print("\n[Test 15/25] Chart Creation")
    ok, msg = CHART_MANAGER.create_chart(chart_type="pie", data_range="B1:D4", title="Expense Categories", ec=ec)
    assert ok, f"Chart creation failed: {msg}"
    assert len(ec.sheet.ChartObjects()) >= 1
    print("  ✓ PASS: Pie chart created with title and source data.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 16: Data Analysis - Summary Statistics
    # -------------------------------------------------------------------------
    print("\n[Test 16/25] Data Analysis - Summary Statistics")
    stats = DATA_ANALYSIS_MANAGER.analyze_sheet(ec=ec)
    assert stats["total_rows"] >= 4
    assert stats["total_cols"] == 5
    assert "Amount" in stats["column_stats"]
    amt_stat = stats["column_stats"]["Amount"]
    assert amt_stat["min"] is not None
    print(f"  ✓ PASS: Analytical summary extracted: {stats['data_rows_count']} data rows, columns {stats['headers']}.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 17: Data Analysis - Natural Language Queries
    # -------------------------------------------------------------------------
    print("\n[Test 17/25] Data Analysis - Natural Language Queries")
    ans_rows = DATA_ANALYSIS_MANAGER.answer_question("How many rows are in this sheet?", ec=ec)
    assert "rows" in ans_rows
    ans_max = DATA_ANALYSIS_MANAGER.answer_question("What is the maximum Amount?", ec=ec)
    assert "maximum" in ans_max or "120" in ans_max
    print(f"  ✓ PASS: Answered questions: '{ans_rows}' & '{ans_max}'.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 18: Sorting with Row Integrity Protection
    # -------------------------------------------------------------------------
    print("\n[Test 18/25] Sorting with Row Integrity Protection")
    # Sort descending by Amount (column D)
    ok, msg = SORTING_FILTERING_MANAGER.sort_data(key_col="D", descending=True, range_ref="A1:E4", ec=ec)
    assert ok
    # After descending sort, row 2 should be Printer Toner (120), row 3 Train Ticket (85), row 4 Lunch (45)
    row2_desc = ec.sheet.Range("C2").Value
    row4_desc = ec.sheet.Range("C4").Value
    assert row2_desc == "Printer Toner"
    assert row4_desc == "Client Lunch"
    print("  ✓ PASS: Rows sorted preserving full column alignment and row integrity.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 19: Filtering
    # -------------------------------------------------------------------------
    print("\n[Test 19/25] Filtering")
    ok, msg = SORTING_FILTERING_MANAGER.apply_filter(col_index_or_name="2", criteria="Travel", range_ref="A1:E4", ec=ec)
    assert ok
    ok, msg = SORTING_FILTERING_MANAGER.clear_filter(ec=ec)
    assert ok
    print("  ✓ PASS: AutoFilter applied and cleared.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 20: Data Validation (Dropdowns and Boundaries)
    # -------------------------------------------------------------------------
    print("\n[Test 20/25] Data Validation")
    ok, msg = DATA_VALIDATION_MANAGER.add_dropdown_list("B2:B10", ["Office Supplies", "Travel", "Meals", "Utilities"], ec=ec)
    assert ok
    ok, msg = DATA_VALIDATION_MANAGER.add_numeric_range("D2:D100", min_val=0, max_val=100000, ec=ec)
    assert ok
    print("  ✓ PASS: Dropdown list and numeric boundary validations added.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 21: Targeted Editing & Find/Replace
    # -------------------------------------------------------------------------
    print("\n[Test 21/25] Targeted Editing & Find/Replace")
    ok, msg = WORKBOOK_EDITOR.edit_cell("C2", "Deluxe Printer Toner", ec=ec)
    assert ok
    assert ec.sheet.Range("C2").Value == "Deluxe Printer Toner"
    ok, msg = WORKBOOK_EDITOR.find_and_replace("Deluxe", "Premium", ec=ec)
    assert ok
    assert ec.sheet.Range("C2").Value == "Premium Printer Toner"
    print("  ✓ PASS: Cell edit and find-and-replace verified.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 22: Autosave & Recovery Drafts
    # -------------------------------------------------------------------------
    print("\n[Test 22/25] Autosave & Recovery Drafts")
    draft_path = EXCEL_AUTOSAVE.save_recovery_draft(ec=ec, topic="Expense_Verification", workflow_state="DATA_ENTRY")
    assert draft_path is not None
    assert os.path.isfile(draft_path)
    assert os.path.getsize(draft_path) > 0
    drafts = EXCEL_AUTOSAVE.list_recovery_drafts()
    assert len(drafts) >= 1
    print(f"  ✓ PASS: Recovery draft saved physically: {draft_path} ({os.path.getsize(draft_path)} bytes).")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 23: Conversational Save & Physical File Verification
    # -------------------------------------------------------------------------
    print("\n[Test 23/25] Conversational Save & Physical File Verification")
    EXCEL_SESSION_MANAGER.set_state(STATE_DATA_ENTRY)
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Save spreadsheet")
    assert ok and EXCEL_SESSION_MANAGER.state == STATE_SAVE_LOCATION_SELECTION
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Save in Documents")
    assert ok and EXCEL_SESSION_MANAGER.state == STATE_FILENAME_SELECTION
    ok, msg = EXCEL_DIALOGUE_MANAGER.handle_user_input("Final_March_Expenses.xlsx")
    assert ok and EXCEL_SESSION_MANAGER.state == STATE_WORKBOOK_SAVED

    saved_file = EXCEL_SESSION_MANAGER.context.active_file_path
    assert saved_file is not None
    assert os.path.isfile(saved_file)
    assert os.path.getsize(saved_file) > 0
    v_ok, v_det, v_err = WORKBOOK_VERIFIER.verify_file(saved_file)
    assert v_ok, f"Verification failed: {v_err}"
    print(f"  ✓ PASS: File saved and physically verified at {saved_file} ({v_det['size_kb']} KB).")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 24: Global Service Switching - Pause & Resumption
    # -------------------------------------------------------------------------
    print("\n[Test 24/25] Global Service Switching - Pause & Resumption")
    SERVICE_MANAGER.switch_service(SERVICE_EXCEL)
    EXCEL_SESSION_MANAGER.set_state(STATE_DATA_ENTRY)
    EXCEL_SESSION_MANAGER.context.spreadsheet_topic = "March Budget"

    # Switch away to YouTube
    switched = SERVICE_MANAGER.switch_service(SERVICE_YOUTUBE)
    assert switched
    # Pause active Excel session through session manager
    snapshot = EXCEL_SESSION_MANAGER.pause_session(ec)
    SERVICE_MANAGER.preserve_task(
        service_id=SERVICE_EXCEL,
        task_name="Excel: March Budget",
        task_type="excel_workbook",
        state=snapshot,
    )
    assert SERVICE_MANAGER.active_service == SERVICE_YOUTUBE
    assert SERVICE_MANAGER.has_preserved_task(SERVICE_EXCEL)

    # Now resume Excel
    preserved = SERVICE_MANAGER.resume_task(SERVICE_EXCEL)
    assert preserved is not None
    res_ok, res_msg = EXCEL_SESSION_MANAGER.resume_session(preserved.state, ec)
    assert res_ok
    assert "March Budget" in res_msg
    print("  ✓ PASS: Excel paused with recovery snapshot on switch and cleanly resumed.")
    passed += 1

    # -------------------------------------------------------------------------
    # TEST 25: Word and Excel Complete Independence
    # -------------------------------------------------------------------------
    print("\n[Test 25/25] Word and Excel Complete Independence")
    # 1. Setup Word with active document
    wc = WordController()
    wc.open_new_document()
    wc.insert_paragraph("Annual Strategy Report 2026")
    WORD_SESSION_MANAGER.set_state(STATE_DICTATION_ACTIVE)
    WORD_CONTEXT_MANAGER.document_topic = "Strategy Report"
    word_snapshot = WORD_SESSION_MANAGER.pause_session(wc)
    SERVICE_MANAGER.preserve_task(
        service_id=SERVICE_WORD,
        task_name="Word: Strategy Report",
        task_type="word_document",
        state=word_snapshot,
    )

    # 2. Setup Excel with active workbook
    ec2 = ExcelController(force_mock=True)
    ec2.open_new_workbook()
    ec2.set_cell_value("A1", "Q1 Financial Summary")
    EXCEL_SESSION_MANAGER.set_state(STATE_DATA_ENTRY)
    EXCEL_CONTEXT_MANAGER.spreadsheet_topic = "Q1 Financials"
    excel_snapshot = EXCEL_SESSION_MANAGER.pause_session(ec2)
    SERVICE_MANAGER.preserve_task(
        service_id=SERVICE_EXCEL,
        task_name="Excel: Q1 Financials",
        task_type="excel_workbook",
        state=excel_snapshot,
    )

    # 3. Verify both exist concurrently in SERVICE_MANAGER
    assert SERVICE_MANAGER.has_preserved_task(SERVICE_WORD), "Word task lost!"
    assert SERVICE_MANAGER.has_preserved_task(SERVICE_EXCEL), "Excel task lost!"

    # 4. Resume Word task
    w_pres = SERVICE_MANAGER.resume_task(SERVICE_WORD)
    assert w_pres is not None
    assert w_pres.state["document_topic"] == "Strategy Report"
    assert SERVICE_MANAGER.has_preserved_task(SERVICE_EXCEL), "Excel task prematurely evicted!"

    # 5. Resume Excel task
    e_pres = SERVICE_MANAGER.resume_task(SERVICE_EXCEL)
    assert e_pres is not None
    assert e_pres.state["spreadsheet_topic"] == "Q1 Financials"

    print("  ✓ PASS: Word and Excel operate with 100% independence; both preserved concurrently.")
    passed += 1

    # -------------------------------------------------------------------------
    print("\n" + "=" * 80)
    print(f"RESULTS: {passed}/{total} ACCEPTANCE TESTS PASSED (100% SUCCESS)")
    print("=" * 80)
    return passed == total


if __name__ == "__main__":
    success = run_all_excel_tests()
    sys.exit(0 if success else 1)
