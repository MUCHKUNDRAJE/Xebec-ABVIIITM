import React from "react";
import {
  Card,
  CardHeader,
  CardTitle,
  CardContent,
} from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  CartesianGrid,
} from "recharts";
import { Calendar, Download } from "lucide-react";

function Reportpage() {
  const orderData = [
    { name: "Jan 2", orders: 400, sales: 24000 },
    { name: "Jan 3", orders: 600, sales: 13980 },
    { name: "Jan 4", orders: 800, sales: 9800 },
    { name: "Jan 5", orders: 700, sales: 20000 },
    { name: "Jan 6", orders: 500, sales: 15000 },
    { name: "Jan 7", orders: 300, sales: 8000 },
  ];

  const tableData = [
    { name: "Computer paper", sku: "FG758949", sold: 120, total: 45, status: "Active", price: "$56.99" },
    { name: "Linen paper", sku: "FH857940", sold: 356, total: 56, status: "In stock", price: "$167.99" },
    { name: "Smooth cardstock", sku: "W748939", sold: 446, total: 123, status: "Out of stock", price: "$747.99" },
    { name: "Marble cardstock", sku: "GFD7890", sold: 1623, total: 35, status: "In stock", price: "$34.76" },
    { name: "Canvas cardstock", sku: "K849035", sold: 164, total: 2338, status: "Low stock", price: "$345.45" },
    { name: "Vellum", sku: "L748395", sold: 456, total: 10, status: "In stock", price: "$34.00" },
  ];

  return (
    <div className="flex h-screen bg-gray-50">
      {/* Sidebar */}
      <aside className="w-64 bg-white border-r flex flex-col">
        <div className="px-6 py-4 border-b flex items-center gap-2">
          <div className="h-8 w-8 bg-green-500 rounded-lg" />
          <span className="font-semibold text-sm text-blue-500 bbh-sans">SkillSim</span>
        </div>
        <nav className="flex-1 py-4 space-y-1">
          {[ "Report"].map(
            (item) => (
              <button
                key={item}
                className={`w-full text-left px-6 py-2 text-gray-600 hover:bg-gray-100 ${
                  item === "Report" ? "bg-gray-100 font-medium" : ""
                }`}
              >
                {item}
              </button>
            )
          )}
        </nav>
      </aside>



      {/* Main content */}
      <main className="flex-1 overflow-y-auto">
        {/* Header */}
        <header className="flex justify-between items-center px-8 py-4 bg-white border-b">
          <h1 className="text-xl font-semibold">Order statistics</h1>
          <div className="flex items-center gap-3">
            <Button variant="outline" className="flex items-center gap-2">
              <Download className="w-4 h-4" /> Export
            </Button>
            <Button variant="outline" className="flex items-center gap-2">
              <Calendar className="w-4 h-4" /> 2/11/20 - 2/11/20
            </Button>
            <div className="h-8 w-8 rounded-full bg-gray-300" />
          </div>
        </header>
    <div className="h-96 w-full  flex items-center flex-col justify-center ">
                 <h1 className="text-8xl ml-6 mb-2">🎉</h1>
                 <h1 className="text-2xl bbh-sans text-blue-400   ">Congratulation</h1>
                 <p className="inter text-xl font-medium text-gray-500">Your successfully cover your Debate   </p>
    </div>

    
      </main>
    </div>
  );
}

export default Reportpage;
