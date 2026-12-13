// Future caption expansion. Original dialogue; sources establish relationships,
// never that these invented Cantina exchanges occurred in canon.
export const relationshipExpansion={
 version:'1.2.0',
 sources:{
  dookuRelationship:{title:'Count Dooku — official Databank',url:'https://www.starwars.com/databank/count-dooku',verified:'2026-12-13',facts:['Yoda trained Dooku','Dooku was Qui-Gon Jinn\'s master'],kind:'relationship-evidence-original-dialogue'},
  ploRelationship:{title:'Plo Koon — official Databank',url:'https://www.starwars.com/databank/plo-koon',verified:'2026-12-13',facts:['Plo brought Ahsoka to the Jedi Order and shared a special bond with her','Plo was devoted to protecting his clones'],kind:'relationship-evidence-original-dialogue'},
  chirrutRelationship:{title:'Chirrut Imwe — official Databank',url:'https://www.starwars.com/databank/chirrut-imwe',verified:'2026-12-13',facts:['Baze is Chirrut\'s best friend','Baze\'s pragmatic outlook contrasts with Chirrut\'s spiritual discipline'],kind:'relationship-evidence-original-dialogue'}
 },
 pairs:[
  {id:'dooku-yoda-titles',a:'COUNTDOOKU',b:'GRANDMASTERYODA',relationship:'former-master-apprentice',source:'dookuRelationship',
   ab:['A title does command a certain measure of attention.','Attention, yes. Wisdom, no title can promise.','You remain unimpressed by the conventions of my world.'],
   ba:['An answer prepared, already you have.','I prefer to arrive at a discussion with a considered position.','Room for a different answer, leave you must.']},
  {id:'dooku-quigon-questions',a:'COUNTDOOKU',b:'QUIGONJINN',relationship:'former-master-apprentice-crossover',source:'dookuRelationship',
   ab:['I taught you to question the Council.','You also taught me to recognize a convenient answer.','You have retained a talent for making instruction difficult.'],
   ba:['You listen for agreement before the other person has finished.','And you still mistake resistance for insight.','Then let us hear one another out before deciding.']},
  {id:'plo-ahsoka-responsibility',a:'PLOKOON',b:'AHSOKATANO',relationship:'jedi-bond',source:'ploRelationship',
   ab:['You are watching the door more than the company, Ahsoka.','I am making sure nobody gets left behind.','That is a responsibility worth remembering, even here.'],
   ba:['Master Plo, how do you make a difficult choice sound so calm?','Calm does not mean that the choice is easy.','Then I can keep practicing the calm part.']},
  {id:'chirrut-baze-quiet',a:'CHIRRUTIMWE',b:'BAZEMALBUS',relationship:'best-friends',source:'chirrutRelationship',
   ab:['You have counted the exits again, Baze.','Someone has to notice where trouble will come from.','I notice that you have left room for me beside you.'],
   ba:['Can we enjoy one quiet moment without a lesson?','Of course. I will leave you to explain it when you are ready.','I should have asked for a quieter moment.']}
 ]
};
export function appendRelationshipExpansion(db,expansion=relationshipExpansion){
 const result=structuredClone(db);result.version=expansion.version;
 for(const [id,source] of Object.entries(expansion.sources)){if(result.sources[id])throw Error('Source ID collision '+id);result.sources[id]=source;}
 for(const pair of expansion.pairs){
  if(!result.characters[pair.a]||!result.characters[pair.b])throw Error('Exact persona unavailable '+pair.id);
  for(const reverse of [false,true]){const from=reverse?pair.b:pair.a,to=reverse?pair.a:pair.b,id=pair.id+(reverse?':reverse':':forward');if(result.exchanges.some(e=>e.id===id))throw Error('Exchange ID collision '+id);
   result.exchanges.push({id,from,to,relationship:pair.relationship,source:pair.source,contentClass:'bespoke',conditions:{setting:'cantina-crossover',canonMeetingClaim:false},turns:(reverse?pair.ba:pair.ab).map((text,i)=>({speaker:i%2?to:from,text,kind:'original',voiceMode:result.characters[i%2?to:from].voiceMode}))});
   result.relationships.push({from,to,kind:pair.relationship,source:pair.source,claimScope:'sourced-relationship-original-dialogue'});
  }
 }
 return result;
}
