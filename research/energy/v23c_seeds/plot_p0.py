"""Vẽ lại diễn biến P0 từ các CSV đã kiểm toán."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from analyze_p0 import OUT

data = pd.read_csv(OUT/"room27.csv")
rooms = pd.read_csv(OUT/"rooms.csv")
plt.rcParams.update({"font.family":"DejaVu Sans","font.size":10,"text.color":"#162d45",
                     "axes.labelcolor":"#162d45","xtick.color":"#415568","ytick.color":"#415568"})
fig, (ax,bar)=plt.subplots(1,2,figsize=(13,5.5),gridspec_kw={"width_ratios":[1.6,1]})
fig.subplots_adjust(top=.78,bottom=.19,left=.065,right=.96,wspace=.29)
fig.text(.052,.917,"Minneapolis 1015   /   Phòng 27 vẫn dưới 294 K lúc 10h",fontsize=18,weight="bold")
fig.text(.052,.852,"V23c  •  4 seed occupancy  •  21–24/02/2023  •  giờ đo của simulator",fontsize=11,color="#475e70")
for a in [ax,bar]:
    a.spines[:].set_visible(False)
    a.tick_params(length=0,pad=6)
    a.set_axisbelow(True)
ax.grid(axis="y",color="#e2e9ef")
ax.axhspan(294,295,facecolor="#e4f1ec")
ax.axhline(294,color="#38755c",ls="--",lw=1)
ax.text(3.07,294.28,"Ngưỡng tiện nghi 294 K",color="#316951")
ax.axvline(6,color="#7d8c9a",ls=":",lw=1.3)
for day,color in zip([21,22,23,24],["#ad4320","#4379ac","#137567","#c58b10"]):
    z=data[data.day==day].groupby("minute").temp_k.agg(["mean","min","max"])
    h=z.index.to_numpy()/60
    ax.plot(h,z["mean"],lw=2.2,color=color,label=f"{day}/02")
    ax.fill_between(h,z["min"],z["max"],color=color,alpha=.19)
ax.set(xlim=(3,10),ylim=(284,295),xticks=range(3,11),xticklabels=[f"{j:02}h" for j in range(3,11)])
ax.set_title("Nhiệt độ phòng 27 (K)",loc="left",weight="bold",pad=12)
ax.legend(ncol=4,loc="lower right",frameon=False,fontsize=9)
bar.set_title("Phạt tiện nghi 06–10h (µđ/tuần)",loc="left",weight="bold",pad=12)
z=rooms.head(8).iloc[::-1]
bars=bar.barh(z.room.str.replace("room_","Phòng "),z.micro,color=["#8baac1"]*2+["#31658b"]*5+["#ad4320"],height=.64)
bar.bar_label(bars,fmt="%.1f",padding=5)
bar.set_xlim(0,550)
bar.set_xticks([])
fig.text(.065,.062,"Đường biểu diễn trung bình bốn seed, dải mờ là min–max. Biểu đồ bên phải lấy tám phòng có mức phạt cao nhất.",fontsize=9.5,color="#475e70")
fig.savefig(OUT/"p0.png",dpi=140)
