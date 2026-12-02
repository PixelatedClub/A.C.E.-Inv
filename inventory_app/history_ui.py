"""Animated local inventory history, rendered with Tk's native canvas."""
import tkinter as tk
from tkinter import ttk
from datetime import date

from .history import inventory_history, METRICS

def blend(widget, first, second, amount):
    a=widget.winfo_rgb(first)
    b=widget.winfo_rgb(second)
    return '#'+''.join(f'{round((x+(y-x)*amount)/257):02x}' for x,y in zip(a,b))


class HistoryWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.title('A.C.E. Inventory History')
        self.geometry('1120x760')
        self.minsize(780,580)
        self.columnconfigure(0,weight=1)
        self.rowconfigure(3,weight=1)
        self.service = app.service
        self.style = app.style
        self.data = inventory_history(self.service)
        self.start_day = 0
        self.end_day = len(self.data['dates'])-1
        self.timer = None
        self.playing = False
        self.metric = tk.StringVar(self,value=METRICS[0])
        self.position = tk.DoubleVar(self,value=0)
        self.speed = tk.StringVar(self,value='1x')
        header=ttk.Frame(self,padding=(20,18))
        header.grid(row=0,column=0,sticky='ew')
        ttk.Label(header,text='Inventory through time',font=('Segoe UI',23,'bold')).pack(side='left')
        ttk.Button(header,text='Refresh',command=self.refresh).pack(side='right')
        controls=ttk.Frame(self,padding=(20,0,20,14))
        controls.grid(row=1,column=0,sticky='ew')
        metric=ttk.Combobox(controls,textvariable=self.metric,values=METRICS,state='readonly',width=30)
        metric.pack(side='left')
        metric.bind('<<ComboboxSelected>>',lambda event:self.draw())
        self.play_button=ttk.Button(controls,text='Play',command=self.toggle)
        self.play_button.pack(side='left',padx=10)
        ttk.Button(controls,text='Restart',command=self.restart).pack(side='left')
        ttk.Combobox(controls,textvariable=self.speed,values=['0.5x','1x','2x','4x'],state='readonly',width=5).pack(side='left',padx=10)
        range_bar=ttk.Frame(self,padding=(20,0,20,12))
        range_bar.grid(row=2,column=0,sticky='ew')
        self.from_date=tk.StringVar(self,value=self.data['dates'][0])
        self.to_date=tk.StringVar(self,value=self.data['dates'][-1])
        for label,variable in [('From',self.from_date),('To',self.to_date)]:
            ttk.Label(range_bar,text=label).pack(side='left',padx=(0,5))
            entry=ttk.Entry(range_bar,textvariable=variable,width=11)
            entry.pack(side='left',padx=(0,8))
            entry.bind('<Return>',lambda event:self.apply_dates())
        ttk.Button(range_bar,text='Apply',command=self.apply_dates).pack(side='left',padx=(0,10))
        ttk.Button(range_bar,text='Zoom in',command=lambda:self.zoom(0.5)).pack(side='left',padx=2)
        ttk.Button(range_bar,text='Zoom out',command=lambda:self.zoom(2)).pack(side='left',padx=2)
        ttk.Button(range_bar,text='All dates',command=self.all_dates).pack(side='left',padx=2)
        ttk.Button(range_bar,text='<',width=3,command=lambda:self.pan(-1)).pack(side='left',padx=(8,2))
        ttk.Button(range_bar,text='>',width=3,command=lambda:self.pan(1)).pack(side='left',padx=2)
        self.canvas=tk.Canvas(self,highlightthickness=0)
        self.canvas.grid(row=3,column=0,sticky='nsew',padx=20)
        self.canvas.bind('<Configure>',lambda event:self.draw())
        self.canvas.bind('<MouseWheel>',self.wheel_zoom)
        self.canvas.bind('<<ThemeChanged>>',lambda event:self.draw())
        self.slider=ttk.Scale(self,variable=self.position,from_=0,to=max(1,len(self.data['dates'])-1),command=lambda value:self.draw())
        self.slider.grid(row=4,column=0,sticky='ew',padx=20,pady=(12,4))
        self.date_label=ttk.Label(self)
        self.date_label.grid(row=5,column=0,sticky='w',padx=20)
        ttk.Label(self,text='Scroll over the graph to zoom. Use < and > to move through the selected dates.\nCumulative values use retained records, including stock additions and removals. Earlier imports and deleted history can limit coverage.',wraplength=1000,justify='left').grid(row=6,column=0,sticky='w',padx=20,pady=(12,18))
        self.bind('<Destroy>',self.destroyed,add='+')
        self.after_idle(self.draw)

    def refresh(self):
        was_full=self.start_day==0 and self.end_day==len(self.data['dates'])-1
        first,last=self.from_date.get(),self.to_date.get()
        self.data=inventory_history(self.service)
        if was_full:
            self.all_dates()
        else:
            self.from_date.set(first)
            self.to_date.set(last)
            self.apply_dates()

    def set_range(self, start, end):
        maximum=len(self.data['dates'])-1
        self.start_day=max(0,min(int(start),maximum))
        self.end_day=max(self.start_day,min(int(end),maximum))
        self.from_date.set(self.data['dates'][self.start_day])
        self.to_date.set(self.data['dates'][self.end_day])
        self.slider.configure(from_=self.start_day,to=max(self.start_day+1,self.end_day))
        self.position.set(min(max(self.position.get(),self.start_day),self.end_day))
        self.draw()

    def apply_dates(self):
        from tkinter import messagebox
        try:
            first=date.fromisoformat(self.from_date.get().strip())
            last=date.fromisoformat(self.to_date.get().strip())
            if first>last:
                raise ValueError('The start date must come before the end date.')
            origin=date.fromisoformat(self.data['dates'][0])
            final=date.fromisoformat(self.data['dates'][-1])
            if last<origin or first>final:
                raise ValueError('Choose dates within the recorded history.')
        except ValueError as error:
            messagebox.showerror('Date range',f'Use YYYY-MM-DD dates. {error}',parent=self)
            return
        self.set_range((first-origin).days,(last-origin).days)

    def all_dates(self):
        self.set_range(0,len(self.data['dates'])-1)

    def zoom(self, factor, anchor=None):
        maximum=len(self.data['dates'])-1
        span=self.end_day-self.start_day
        new_span=min(maximum,max(1,round(max(1,span)*factor)))
        center=(self.start_day+self.end_day)/2 if anchor is None else anchor
        ratio=(center-self.start_day)/max(1,span)
        start=max(0,min(round(center-new_span*ratio),maximum-new_span))
        self.set_range(start,start+new_span)

    def pan(self, direction):
        span=self.end_day-self.start_day
        start=max(0,min(self.start_day+direction*max(1,span//2),len(self.data['dates'])-1-span))
        self.set_range(start,start+span)

    def wheel_zoom(self,event):
        if not event.delta:
            return 'break'
        fraction=min(1,max(0,(event.x-78)/max(1,self.canvas.winfo_width()-233)))
        anchor=self.start_day+(self.end_day-self.start_day)*fraction
        self.zoom(0.65 if event.delta>0 else 1.5,anchor)
        return 'break'

    def destroyed(self,event):
        if event.widget is self and self.timer is not None:
            self.after_cancel(self.timer)
            self.timer=None

    def toggle(self):
        self.playing=not self.playing
        self.play_button.configure(text='Pause' if self.playing else 'Play')
        if self.playing:
            if self.position.get()>=self.end_day:
                self.position.set(self.start_day)
            self.tick()
        elif self.timer is not None:
            self.after_cancel(self.timer)
            self.timer=None

    def restart(self):
        self.position.set(self.start_day)
        self.draw()

    def tick(self):
        self.timer=None
        if not self.playing:
            return
        end=self.end_day
        step=max((end-self.start_day)/450,0.05)*float(self.speed.get().rstrip('x'))
        self.position.set(min(end,self.position.get()+step))
        self.draw()
        if self.position.get()>=end:
            self.playing=False
            self.play_button.configure(text='Play')
        else:
            self.timer=self.after(33,self.tick)

    def draw(self):
        canvas=self.canvas
        canvas.delete('all')
        from .appearance import DEFAULTS,ink
        background=self.style.lookup('TFrame','background') or DEFAULTS['background']
        foreground=self.style.lookup('TLabel','foreground') or ink(background)
        accent=self.style.lookup('TButton','background') or DEFAULTS['accent']
        muted=blend(self,background,foreground,0.65)
        grid=blend(self,background,foreground,0.16)
        canvas.configure(background=background)
        self.configure(background=background)
        width=max(canvas.winfo_width(),650)
        height=max(canvas.winfo_height(),300)
        rows=self.data['series'][self.metric.get()]
        dates=self.data['dates']
        position=min(max(self.position.get(),self.start_day),self.end_day)
        index=int(position)
        fraction=position-index
        groups=list(rows[-1])
        self.date_label.configure(text=f'{dates[index]}     /     Viewing {dates[self.start_day]} to {dates[self.end_day]}')
        left,right,top,bottom=78,width-155,106,height-70
        values=[value for row in rows[self.start_day:self.end_day+1] for value in row.values()] or [0]
        low=min(0,min(values))
        high=max(1,max(values))
        span=high-low
        def x(day):return left+(right-left)*(day-self.start_day)/max(1,self.end_day-self.start_day)
        def y(value):return bottom-(bottom-top)*(value-low)/span
        canvas.create_text(left,26,text=self.metric.get(),anchor='w',fill=muted,font=('Segoe UI',12))
        current={group:rows[index][group]+(rows[min(index+1,len(rows)-1)][group]-rows[index][group])*fraction for group in groups}
        canvas.create_text(left,62,text=f'{sum(current.values()):,.0f}',anchor='w',fill=foreground,font=('Segoe UI',28,'bold'))
        canvas.create_text(right+115,27,text=f"Current stock  {self.data['current_units']:,}",anchor='e',fill=muted,font=('Segoe UI',11))
        for step in range(5):
            value=low+span*step/4
            canvas.create_line(left,y(value),right,y(value),fill=grid)
            canvas.create_text(left-12,y(value),text=f'{value:,.0f}',anchor='e',fill=muted,font=('Segoe UI',10))
        colors={group:blend(self,accent,foreground,order*0.16) for order,group in enumerate(groups)}
        patterns=[(),(7,3),(2,3),(9,3,2,3),(4,3)]
        for order,group in enumerate(groups):
            color=colors[group]
            points=[coordinate for day in range(self.start_day,index+1) for coordinate in (x(day),y(rows[day][group]))]
            points.extend((x(position),y(current[group])))
            if len(points)>=4:
                canvas.create_line(*points,fill=color,width=3,joinstyle='round',dash=patterns[order%len(patterns)])
            canvas.create_oval(x(position)-4,y(current[group])-4,x(position)+4,y(current[group])+4,fill=color,outline='')
        canvas.create_line(x(position),top,x(position),bottom,fill=muted,dash=(3,5))
        for day in sorted({self.start_day,(self.start_day+self.end_day)//2,self.end_day}):
            canvas.create_text(x(day),bottom+22,text=dates[day],fill=muted,font=('Segoe UI',10))
        for order,group in enumerate(groups):
            yy=top+order*55
            color=colors[group]
            canvas.create_text(right+22,yy,text=group,anchor='w',fill=color,font=('Segoe UI',10,'bold'))
            canvas.create_text(right+22,yy+21,text=f'{current[group]:,.0f}',anchor='w',fill=foreground,font=('Segoe UI',15))
