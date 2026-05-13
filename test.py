
from collections import Counter

def minWindow( s: str, t: str) -> str:
  if len(t) > len(s):
    return ""
  need = Counter(t) #Frequency of the characters in t
  panel = {}
  
  req= 0
  need_count= len(need)

  res, res_len= "", float("inf")
  left = 0 


  for right in range(len(s)):
    char= s[right]
    panel[char]= panel.get(char,0) +1

    #check the current char validates the required freq
    if char in need and panel[char]== need[char]:
      req+=1
    while req == need_count:
      if (right -left +1)< res_len:
        res=s[left:right+1]
        res_len= right -left +1
      
      panel[s[left]]-=1
      if s[left] in need and panel[s[left]] < need[s[left]]:
        req-=1
      left+=1
  return res



s='a'
t='a'
print (minWindow(s,t))