import {render,screen,fireEvent} from '@testing-library/react'
import {NotificationBell} from './NotificationBell'
const f=jest.fn()
beforeEach(()=>{localStorage.clear();global.fetch=f;f.mockReset()})
test('notifications are displayed and marked read for the current owner',async()=>{
 f.mockResolvedValue({ok:true,json:async()=>({results:[{id:'doc:one',title:'Document pédagogique déposé',message:'Java',section:'modules'}]})})
 const nav=jest.fn();render(<NotificationBell owner='student-test' token='token' onNavigate={nav}/>);
 fireEvent.click(await screen.findByRole('button',{name:'Notifications (1 non lues)'}));
 fireEvent.click(await screen.findByRole('button',{name:/Document pédagogique déposé/}));
 expect(nav).toHaveBeenCalledWith('modules','doc:one');expect(localStorage.getItem('equiz.notifications.seen.student-test')).toContain('doc:one');
 expect(screen.getByRole('button',{name:'Notifications (0 non lues)'})).toBeInTheDocument()
})

test('Escape closes notifications and restores focus',async()=>{
 f.mockResolvedValue({ok:true,json:async()=>({results:[]})})
 render(<NotificationBell owner='student-test' token='token' onNavigate={jest.fn()}/>);
 const bell=await screen.findByRole('button',{name:'Notifications (0 non lues)'});fireEvent.click(bell);
 expect(screen.getByRole('region',{name:'Centre de notifications'})).toBeInTheDocument();
 fireEvent.keyDown(document,{key:'Escape'});expect(screen.queryByRole('region',{name:'Centre de notifications'})).not.toBeInTheDocument();expect(bell).toHaveFocus();
})
