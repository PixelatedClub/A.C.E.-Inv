"""A searchable item chooser shared by issue and return workflows."""
import tkinter as tk
from tkinter import ttk


def choose_item(app, query, callback, *, allowed_barcodes=None):
    rows = app.service.find_inventory_items(query, allowed_barcodes=allowed_barcodes)
    if not rows:
        app._show_error('No matching items. Search by name, size, WINGS ID or barcode.')
        return
    if len(rows) == 1:
        callback(rows[0])
        return
    window = tk.Toplevel(app)
    window.title('Choose item')
    window.geometry('1000x560')
    window.minsize(650,350)
    window.columnconfigure(0,weight=1)
    window.rowconfigure(1,weight=1)
    query_var = tk.StringVar(window,value=query)
    entry = ttk.Entry(window,textvariable=query_var)
    entry.grid(row=0,column=0,sticky='ew',padx=12,pady=12)
    columns = ['barcode_id','item_name','variant','item_type','available_quantity']
    results = ttk.Frame(window)
    results.grid(row=1,column=0,sticky='nsew',padx=12)
    results.columnconfigure(0,weight=1)
    results.rowconfigure(0,weight=1)
    tree = app._create_tree(results,columns)
    tree.grid(row=0,column=0,sticky='nsew')
    matches = {}
    def refresh(_event=None):
        matches.clear()
        for row in app.service.list_items(search=query_var.get()):
            if allowed_barcodes is None or row['barcode_id'] in allowed_barcodes:
                matches[row['barcode_id']] = row
        tree.delete(*tree.get_children())
        for barcode,row in matches.items():
            tree.insert('', 'end', iid=barcode, values=[row.get(column,'') for column in columns])
    def select(_event=None):
        selected = tree.selection()
        if not selected and len(matches)==1:
            selected = [next(iter(matches))]
        if selected and selected[0] in matches:
            row=matches[selected[0]]
            window.destroy()
            callback(row)
    entry.bind('<KeyRelease>',refresh)
    entry.bind('<Return>',lambda event: select() if len(matches)==1 else tree.focus_set())
    tree.bind('<Double-1>',select)
    tree.bind('<Return>',select)
    ttk.Button(window,text='Select Item',command=select).grid(row=2,column=0,sticky='e',padx=12,pady=12)
    refresh()
    entry.focus_set()
